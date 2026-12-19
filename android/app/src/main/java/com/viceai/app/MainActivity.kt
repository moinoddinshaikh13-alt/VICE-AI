package com.viceai.app

import android.os.Bundle
import android.util.Base64
import android.Manifest
import android.content.pm.PackageManager as AndroidPackageManager
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.provider.OpenableColumns
import android.content.Intent
import android.content.pm.PackageManager
import android.os.BatteryManager
import android.os.Build
import android.content.ClipData
import android.content.ClipboardManager
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity
import androidx.activity.compose.setContent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext

data class ViceInstalledApp(val label: String, val packageName: String, val launchIntent: Intent)

private fun installedLaunchableApps(context: android.content.Context): List<ViceInstalledApp> {
    val intent = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
    return context.packageManager.queryIntentActivities(intent, 0)
        .mapNotNull { info ->
            val launch = context.packageManager.getLaunchIntentForPackage(info.activityInfo.packageName)
                ?: return@mapNotNull null
            ViceInstalledApp(
                info.loadLabel(context.packageManager).toString().take(100),
                info.activityInfo.packageName,
                launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            )
        }
        .distinctBy { it.packageName }
        .sortedBy { it.label.lowercase() }
        .take(100)
}

private fun phoneStatus(context: android.content.Context): String {
    val battery = context.getSystemService(BatteryManager::class.java)
    val percent = battery?.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY) ?: -1
    val power = battery?.isCharging ?: false
    val manager = context.getSystemService(android.content.Context.CONNECTIVITY_SERVICE) as android.net.ConnectivityManager
    val network = manager.activeNetwork
    val capabilities = network?.let { manager.getNetworkCapabilities(it) }
    val connection = when {
        capabilities == null -> "Offline"
        capabilities.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI) -> "Wi-Fi"
        capabilities.hasTransport(android.net.NetworkCapabilities.TRANSPORT_CELLULAR) -> "Mobile data"
        capabilities.hasTransport(android.net.NetworkCapabilities.TRANSPORT_ETHERNET) -> "Ethernet"
        else -> "Connected"
    }
    return "Device: ${Build.MANUFACTURER} ${Build.MODEL}\nAndroid: ${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})\nBattery: ${if (percent in 0..100) "$percent%" else "Unavailable"}${if (power) " · Charging" else ""}\nNetwork: $connection"
}

class MainActivity : FragmentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { VicePairingHome(VicePairingClient(applicationContext)) }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun VicePairingHome(client: VicePairingClient) {
    val context = LocalContext.current
    var address by remember { mutableStateOf("https://") }
    var fingerprint by remember { mutableStateOf("") }
    var code by remember { mutableStateOf("") }
    var deviceName by remember { mutableStateOf(android.os.Build.MODEL ?: "Android phone") }
    var appName by remember { mutableStateOf("notepad") }
    var status by remember { mutableStateOf(if (client.isPaired()) "Phone has a saved secure pairing." else "Not paired. Start the VICE Companion API on your PC.") }
    var busy by remember { mutableStateOf(false) }
    var apps by remember { mutableStateOf(emptyList<String>()) }
    var sharedFiles by remember { mutableStateOf(emptyList<ViceSharedFile>()) }
    var localNotifications by remember { mutableStateOf(emptyList<String>()) }
    var phoneInfo by remember { mutableStateOf(phoneStatus(context)) }

    // Decrypted notification content is transient UI state. Hide it after the
    // same short window used by the biometric-bound Keystore authorization.
    LaunchedEffect(localNotifications) {
        if (localNotifications.isNotEmpty()) {
            delay(60_000)
            localNotifications = emptyList()
            status = "Notification history was hidden after its temporary viewing window."
        }
    }
    var pcInfo by remember { mutableStateOf("") }
    var installedApps by remember { mutableStateOf(emptyList<ViceInstalledApp>()) }
    var pendingAction by remember { mutableStateOf<ViceRemoteAction?>(null) }
    var showUnpairConfirm by remember { mutableStateOf(false) }
    var showLocalUnpairConfirm by remember { mutableStateOf(false) }
    var pendingUploadUri by remember { mutableStateOf<android.net.Uri?>(null) }
    var pendingUploadName by remember { mutableStateOf("") }
    val scope = rememberCoroutineScope()
    var chatInput by remember { mutableStateOf("") }
    var chatReply by remember { mutableStateOf("") }
    var voiceBusy by remember { mutableStateOf(false) }
    var offlineSpeechReady by remember { mutableStateOf(false) }
    var offlineSpeechStatus by remember { mutableStateOf("Checking installed offline speech voices…") }
    val offlineSpeech = remember { arrayOfNulls<ViceLocalSpeech>(1) }
    val activeRecognizer = remember { arrayOfNulls<SpeechRecognizer>(1) }
    DisposableEffect(Unit) {
        onDispose {
            activeRecognizer[0]?.let { recognizer ->
                try { recognizer.cancel() } catch (_: Exception) {}
                try { recognizer.destroy() } catch (_: Exception) {}
            }
            activeRecognizer[0] = null
        }
    }

    DisposableEffect(context) {
        val speech = ViceLocalSpeech(context) { ready, message ->
            offlineSpeechReady = ready
            offlineSpeechStatus = message
        }
        offlineSpeech[0] = speech
        onDispose {
            offlineSpeech[0]?.shutdown()
            offlineSpeech[0] = null
        }
    }

    fun startOnDeviceVoiceCapture() {
        if (Build.VERSION.SDK_INT < 31 || !SpeechRecognizer.isOnDeviceRecognitionAvailable(context)) {
            status = "On-device speech recognition is unavailable on this Android device. VICE will not fall back to cloud speech recognition. Type your message instead."
            return
        }
        val recognizer = SpeechRecognizer.createOnDeviceSpeechRecognizer(context)
        activeRecognizer[0] = recognizer
        recognizer.setRecognitionListener(object : RecognitionListener {
            override fun onReadyForSpeech(params: android.os.Bundle?) { status = "Listening on this phone…" }
            override fun onBeginningOfSpeech() {}
            override fun onRmsChanged(rmsdB: Float) {}
            override fun onBufferReceived(buffer: ByteArray?) {}
            override fun onEndOfSpeech() {}
            override fun onError(error: Int) {
                voiceBusy = false
                recognizer.destroy()
                activeRecognizer[0] = null
                status = "On-device speech recognition failed (code $error). No cloud fallback was attempted."
            }
            override fun onResults(results: android.os.Bundle?) {
                val spoken = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull().orEmpty()
                chatInput = spoken.take(4000)
                voiceBusy = false
                recognizer.destroy()
                activeRecognizer[0] = null
                status = if (spoken.isBlank()) "No speech was recognized." else "Speech transcribed locally. Review the text, then press Send to PC."
            }
            override fun onPartialResults(partialResults: android.os.Bundle?) {}
            override fun onEvent(eventType: Int, params: android.os.Bundle?) {}
        })
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true)
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, false)
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
        }
        try {
            voiceBusy = true
            recognizer.startListening(intent)
        } catch (e: Exception) {
            voiceBusy = false
            recognizer.destroy()
            activeRecognizer[0] = null
            status = "Could not start on-device speech recognition: ${e.message}"
        }
    }

    val audioPermission = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) startOnDeviceVoiceCapture()
        else status = "Microphone permission denied. VICE did not record audio."
    }

    fun runTask(task: suspend () -> String) {
        if (busy) return
        busy = true
        scope.launch {
            try {
                status = withContext(Dispatchers.IO) { task() }
            } catch (e: Exception) {
                status = "Error: ${e.message ?: e.javaClass.simpleName}"
            } finally {
                busy = false
            }
        }
    }

    fun sendPhoneChat() {
        val outgoing = chatInput.trim()
        if (outgoing.isBlank() || busy || !client.isPaired()) return
        chatInput = ""
        busy = true
        scope.launch {
            try {
                val answer = withContext(Dispatchers.IO) { client.sendChat(outgoing) }
                chatReply = answer
                status = "Reply received from the local PC model. No action was executed."
            } catch (e: Exception) {
                status = "Chat failed: ${e.message ?: e.javaClass.simpleName}"
            } finally {
                busy = false
            }
        }
    }

    fun loadApps() {
        if (busy) return
        busy = true
        scope.launch {
            try {
                val found = withContext(Dispatchers.IO) { client.listApps() }
                apps = found
                status = if (found.isEmpty()) "No allowlisted applications were discovered on the PC." else "Loaded ${found.size} available application aliases."
            } catch (e: Exception) {
                status = "Error: ${e.message ?: e.javaClass.simpleName}"
            } finally { busy = false }
        }
    }

    fun proposeLaunch() {
        if (busy || !client.isPaired()) return
        val requestedApp = appName.trim()
        if (requestedApp.isBlank()) return
        busy = true
        pendingAction = null
        scope.launch {
            try {
                val action = withContext(Dispatchers.IO) { client.proposeOpen(requestedApp) }
                pendingAction = action
                status = "Approval required on this phone. Nothing has run yet."
            } catch (e: Exception) {
                status = "Error: ${e.message ?: e.javaClass.simpleName}"
            } finally { busy = false }
        }
    }


    fun approvePending() {
        val action = pendingAction ?: return
        if (busy) return
        val activity = context as? FragmentActivity
        if (activity == null) {
            status = "Biometric approval is unavailable in this activity."
            return
        }
        val biometricStatus = BiometricManager.from(activity).canAuthenticate(
            BiometricManager.Authenticators.BIOMETRIC_STRONG
        )
        if (biometricStatus != BiometricManager.BIOMETRIC_SUCCESS) {
            status = "A configured strong biometric is required to approve a PC action."
            return
        }
        val signature = try {
            client.prepareStepUpSignature(action)
        } catch (error: Exception) {
            status = "Biometric signing key unavailable: ${error.message ?: error.javaClass.simpleName}"
            return
        }
        val promptInfo = BiometricPrompt.PromptInfo.Builder()
            .setTitle("Approve VICE action")
            .setSubtitle("Authenticate to open ${action.app} on your PC")
            .setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG)
            .setNegativeButtonText("Cancel")
            .build()
        val prompt = BiometricPrompt(
            activity,
            ContextCompat.getMainExecutor(activity),
            object : BiometricPrompt.AuthenticationCallback() {
                override fun onAuthenticationError(errorCode: Int, errString: CharSequence) {
                    busy = false
                    status = "Biometric approval canceled: $errString"
                }

                override fun onAuthenticationFailed() {
                    status = "Biometric not recognized. Try again or cancel."
                }

                override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
                    val authenticatedSignature = result.cryptoObject?.signature
                    val signed = try {
                        authenticatedSignature?.sign()
                            ?: throw IllegalStateException("Biometric signing operation was not returned.")
                    } catch (error: Exception) {
                        busy = false
                        status = "Biometric signing failed: ${error.message ?: error.javaClass.simpleName}"
                        return
                    }
                    val encoded = Base64.encodeToString(signed, Base64.NO_WRAP)
                    scope.launch {
                        try {
                            status = withContext(Dispatchers.IO) {
                                client.approveAction(action, encoded)
                            }
                            pendingAction = null
                        } catch (error: Exception) {
                            status = "Action failed: ${error.message ?: error.javaClass.simpleName}"
                        } finally {
                            busy = false
                        }
                    }
                }
            }
        )
        busy = true
        try {
            prompt.authenticate(promptInfo, BiometricPrompt.CryptoObject(signature))
            status = "Authenticate on this phone to approve the exact pending PC action."
        } catch (error: Exception) {
            busy = false
            status = "Could not start biometric approval: ${error.message ?: error.javaClass.simpleName}"
        }
    }

    fun viewLocalNotifications() {
        if (busy) return
        val activity = context as? FragmentActivity
        if (activity == null) {
            status = "Biometric notification-history access is unavailable in this activity."
            return
        }
        val biometricStatus = BiometricManager.from(activity).canAuthenticate(
            BiometricManager.Authenticators.BIOMETRIC_STRONG
        )
        if (biometricStatus != BiometricManager.BIOMETRIC_SUCCESS) {
            status = "A configured strong biometric is required to decrypt local notification history."
            return
        }
        val cipher = try {
            ViceNotificationStore.createDecryptionCipher(context)
        } catch (error: Exception) {
            status = "Biometric notification key unavailable (${error.javaClass.simpleName}). Existing data was not cleared."
            return
        }
        val promptInfo = BiometricPrompt.PromptInfo.Builder()
            .setTitle("Unlock VICE notification history")
            .setSubtitle("Authenticate to decrypt notifications stored on this phone")
            .setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG)
            .setNegativeButtonText("Cancel")
            .build()
        val prompt = BiometricPrompt(
            activity,
            ContextCompat.getMainExecutor(activity),
            object : BiometricPrompt.AuthenticationCallback() {
                override fun onAuthenticationError(errorCode: Int, errString: CharSequence) {
                    busy = false
                    status = "Notification-history unlock canceled: $errString"
                }

                override fun onAuthenticationFailed() {
                    status = "Biometric not recognized. Try again or cancel."
                }

                override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
                    val authenticatedCipher = result.cryptoObject?.cipher
                    if (authenticatedCipher == null) {
                        busy = false
                        status = "Biometric verification did not return the protected decryption operation."
                        return
                    }
                    scope.launch {
                        try {
                            val entries = withContext(Dispatchers.IO) {
                                ViceNotificationStore.list(context, authenticatedCipher)
                            }
                            localNotifications = entries.map { item ->
                                "${item.optString("package")}: ${item.optString("title")} — ${item.optString("text")}"
                            }
                            status = if (localNotifications.isEmpty()) {
                                "No locally stored notifications."
                            } else {
                                "Showing biometric-protected notification history stored on this phone."
                            }
                        } catch (error: Exception) {
                            localNotifications = emptyList()
                            status = "Notification history could not be decrypted (${error.javaClass.simpleName}). Existing data was not cleared."
                        } finally {
                            busy = false
                        }
                    }
                }
            }
        )
        busy = true
        try {
            prompt.authenticate(promptInfo, BiometricPrompt.CryptoObject(cipher))
            status = "Authenticate on this phone to decrypt its local notification history."
        } catch (error: Exception) {
            busy = false
            status = "Could not start biometric notification-history unlock (${error.javaClass.simpleName})."
        }
    }

    fun rejectPending() {
        val action = pendingAction ?: return
        if (busy) return
        busy = true
        scope.launch {
            try {
                status = withContext(Dispatchers.IO) { client.rejectAction(action) }
            } catch (e: Exception) {
                status = "Could not reject action: ${e.message ?: e.javaClass.simpleName}"
            } finally {
                pendingAction = null
                busy = false
            }
        }
    }

    fun selectedFileName(uri: android.net.Uri): String {
        val cursor = context.contentResolver.query(uri, null, null, null, null)
        cursor?.use {
            val index = it.getColumnIndex(OpenableColumns.DISPLAY_NAME)
            if (index >= 0 && it.moveToFirst()) return it.getString(index)
        }
        return "phone_upload"
    }

    val filePicker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) {
            pendingUploadUri = uri
            pendingUploadName = selectedFileName(uri)
        }
    }

    MaterialTheme(
        colorScheme = darkColorScheme(
            primary = Color(0xFF8AB4FF),
            onPrimary = Color(0xFF102544),
            secondary = Color(0xFF8EE0C0),
            background = Color(0xFF0B1020),
            onBackground = Color(0xFFE7EDF7),
            surface = Color(0xFF111B2D),
            onSurface = Color(0xFFE7EDF7),
            surfaceVariant = Color(0xFF1B2940),
            onSurfaceVariant = Color(0xFFC1CDE0),
            error = Color(0xFFFF8A9A)
        )
    ) {
        if (pendingUploadUri != null) {
            AlertDialog(
                onDismissRequest = { pendingUploadUri = null },
                title = { Text("Confirm file transfer") },
                text = { Text("Send $pendingUploadName to this PC? It will be saved in Documents/ViceTransfers. Maximum 25 MB. The file will not be opened or executed.") },
                confirmButton = {
                    TextButton(onClick = {
                        val uri = pendingUploadUri
                        val name = pendingUploadName
                        pendingUploadUri = null
                        if (uri != null) runTask { client.uploadFile(context.contentResolver, uri, name) }
                    }) { Text("Send file") }
                },
                dismissButton = {
                    TextButton(onClick = { pendingUploadUri = null }) { Text("Cancel") }
                }
            )
        }
        Scaffold(
            containerColor = MaterialTheme.colorScheme.background,
            topBar = {
                TopAppBar(
                    colors = TopAppBarDefaults.topAppBarColors(
                        containerColor = MaterialTheme.colorScheme.surface,
                        titleContentColor = MaterialTheme.colorScheme.onSurface
                    ),
                    title = {
                        Column {
                            Text("VICE Companion")
                            Text("SECURE LOCAL COMPANION", style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.primary)
                        }
                    }
                )
            }
        ) { padding ->
            Column(
                Modifier.padding(padding).padding(16.dp).fillMaxSize()
                    .verticalScroll(rememberScrollState())
            ) {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)
                ) {
                    Column(Modifier.padding(14.dp)) {
                        Text("CURRENT STATUS", style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.primary)
                        Spacer(Modifier.height(4.dp))
                        Text(status, style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                Spacer(Modifier.height(16.dp))
                Text("Secure PC pairing", style = MaterialTheme.typography.titleLarge)
                Text("On Windows, run start_companion.bat. Enter the HTTPS address and the SHA-256 fingerprint printed by Vice. Compare the fingerprint using the PC console.")
                Spacer(Modifier.height(10.dp))
                OutlinedTextField(address, { address = it }, Modifier.fillMaxWidth(), label = { Text("PC HTTPS address") }, singleLine = true)
                OutlinedTextField(fingerprint, { fingerprint = it }, Modifier.fillMaxWidth(), label = { Text("TLS SHA-256 fingerprint") })
                OutlinedTextField(code, { code = it.filter(Char::isDigit).take(8) }, Modifier.fillMaxWidth(), label = { Text("8-digit one-time pairing code") }, singleLine = true)
                OutlinedTextField(deviceName, { deviceName = it.take(80) }, Modifier.fillMaxWidth(), label = { Text("Phone name") }, singleLine = true)
                Spacer(Modifier.height(10.dp))
                Button(
                    enabled = !busy && address.startsWith("https://") && fingerprint.isNotBlank() && code.length == 8 && deviceName.isNotBlank(),
                    onClick = {
                        val addressValue = address
                        val fingerprintValue = fingerprint
                        val codeValue = code
                        val deviceNameValue = deviceName
                        code = ""
                        runTask {
                            val paired = client.pair(addressValue, fingerprintValue, codeValue, deviceNameValue)
                            "Paired securely as ${paired.deviceName}. Device ID: ${paired.deviceId}"
                        }
                    },
                    modifier = Modifier.fillMaxWidth()
                ) { Text(if (busy) "Working…" else "Pair this phone") }
                OutlinedButton(
                    enabled = !busy && client.isPaired(),
                    onClick = { runTask { client.ping() } },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("Test secure connection") }

                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                    Button(
                        enabled = !busy && client.isPaired(),
                        onClick = { runTask { client.emergencyStop() } },
                        modifier = Modifier.weight(1f),
                        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error)
                    ) { Text("Companion stop") }
                    OutlinedButton(
                        enabled = !busy && client.isPaired(),
                        onClick = { runTask { client.resumeCompanion() } },
                        modifier = Modifier.weight(1f)
                    ) { Text("Resume companion") }
                }

                HorizontalDivider(Modifier.padding(vertical = 14.dp))
                Text("Private phone-to-PC chat", style = MaterialTheme.typography.titleLarge)
                Text("Messages travel over the authenticated TLS-pinned connection to your paired PC and are processed by its loopback-only Ollama model. Chat does not execute actions. Voice transcription uses Android on-device recognition only; if unavailable, VICE will not use cloud recognition.")
                OutlinedTextField(
                    value = chatInput,
                    onValueChange = { chatInput = it.take(4000) },
                    modifier = Modifier.fillMaxWidth(),
                    label = { Text("Message Vice") },
                    minLines = 2,
                    maxLines = 5
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                    Button(enabled = !busy && client.isPaired() && chatInput.isNotBlank(), onClick = { sendPhoneChat() }, modifier = Modifier.weight(1f)) { Text("Send to PC") }
                    OutlinedButton(enabled = !busy && !voiceBusy && Build.VERSION.SDK_INT >= 31 && client.isPaired(), onClick = {
                        if (context.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == AndroidPackageManager.PERMISSION_GRANTED) startOnDeviceVoiceCapture()
                        else audioPermission.launch(Manifest.permission.RECORD_AUDIO)
                    }, modifier = Modifier.weight(1f)) { Text(if (voiceBusy) "Listening…" else "On-device voice") }
                }
                if (chatReply.isNotBlank()) {
                    Card(Modifier.fillMaxWidth().padding(vertical = 6.dp)) {
                        Column(Modifier.padding(12.dp)) {
                            Text("VICE", style = MaterialTheme.typography.titleSmall)
                            Text(chatReply)
                        }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                        Button(
                            enabled = offlineSpeechReady && !busy,
                            onClick = {
                                val spoken = offlineSpeech[0]?.speak(chatReply) == true
                                if (!spoken) offlineSpeechStatus = "Offline speech could not start. Check the installed Android speech voice."
                            },
                            modifier = Modifier.weight(1f)
                        ) { Text("Speak reply") }
                        OutlinedButton(
                            enabled = offlineSpeechReady,
                            onClick = {
                                offlineSpeech[0]?.stop()
                                offlineSpeechStatus = "Speech stopped."
                            },
                            modifier = Modifier.weight(1f)
                        ) { Text("Stop speech") }
                    }
                }
                Text(offlineSpeechStatus, style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)

                HorizontalDivider(Modifier.padding(vertical = 14.dp))
                Text("Paired PC status (read-only)", style = MaterialTheme.typography.titleLarge)
                Text("These reports are sent only over the authenticated, TLS-pinned connection to this paired phone. They do not permit PC control.")
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                    OutlinedButton(enabled = !busy && client.isPaired(), onClick = {
                        runTask { withContext(Dispatchers.IO) { client.pcSystemReport() }.also { pcInfo = it } }
                    }, modifier = Modifier.weight(1f)) { Text("PC system") }
                    OutlinedButton(enabled = !busy && client.isPaired(), onClick = {
                        runTask { withContext(Dispatchers.IO) { client.pcStorageReport() }.also { pcInfo = it } }
                    }, modifier = Modifier.weight(1f)) { Text("PC storage") }
                }
                if (pcInfo.isNotBlank()) Text(pcInfo, style = MaterialTheme.typography.bodySmall)

                HorizontalDivider(Modifier.padding(vertical = 14.dp))
                Text("Windows app control", style = MaterialTheme.typography.titleLarge)
                Text("VICE can only launch apps discovered in its Windows allowlist. Every launch requires your approval here on the phone and a strong biometric signature from this device.")
                OutlinedButton(
                    enabled = !busy && client.isPaired(),
                    onClick = { loadApps() },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("Load available PC apps") }
                if (apps.isNotEmpty()) {
                    Text("Available: ${apps.joinToString(", ")}", style = MaterialTheme.typography.bodySmall)
                }
                OutlinedTextField(
                    appName, { appName = it }, Modifier.fillMaxWidth(),
                    label = { Text("Exact app alias (example: notepad)") }, singleLine = true
                )
                Button(
                    enabled = !busy && client.isPaired() && pendingAction == null && appName.isNotBlank(),
                    onClick = { proposeLaunch() },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("Request app launch") }

                pendingAction?.let { action ->
                    Card(Modifier.fillMaxWidth().padding(vertical = 8.dp)) {
                        Column(Modifier.padding(12.dp)) {
                            Text("Approval required", style = MaterialTheme.typography.titleMedium)
                            Text(action.description)
                            Text("This approval expires in 60 seconds. Only this exact action is covered.")
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Button(enabled = !busy, onClick = { approvePending() }) { Text("Approve & execute") }
                                OutlinedButton(enabled = !busy, onClick = { rejectPending() }) { Text("Reject") }
                            }
                        }
                    }
                }

                HorizontalDivider(Modifier.padding(vertical = 14.dp))
                Text("Phone-to-PC file transfer", style = MaterialTheme.typography.titleLarge)
                Text("Select a file to copy it into Documents/ViceTransfers on your PC. Maximum 25 MB. The PC verifies SHA-256 and never uses a path supplied by the phone.")
                Button(
                    enabled = !busy && client.isPaired(),
                    onClick = { filePicker.launch(arrayOf("*/*")) },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("Choose file and transfer to PC") }

                HorizontalDivider(Modifier.padding(vertical = 14.dp))
                Text("PC-to-phone file transfer", style = MaterialTheme.typography.titleLarge)
                Text("Only files you manually place in Documents/ViceShare on the PC are listed. Downloads are saved inside VICE's private app storage and verified with SHA-256.")
                OutlinedButton(
                    enabled = !busy && client.isPaired(),
                    onClick = {
                        if (!busy) {
                            busy = true
                            scope.launch {
                                try {
                                    sharedFiles = withContext(Dispatchers.IO) { client.listSharedFiles() }
                                    status = "Loaded ${sharedFiles.size} shared PC files."
                                } catch (e: Exception) { status = "Error: ${e.message}" }
                                finally { busy = false }
                            }
                        }
                    },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("Refresh PC shared files") }
                sharedFiles.forEach { shared ->
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Column(Modifier.weight(1f)) {
                            Text(shared.name, style = MaterialTheme.typography.bodyMedium)
                            Text("${shared.bytes} bytes", style = MaterialTheme.typography.bodySmall)
                        }
                        OutlinedButton(enabled = !busy, onClick = {
                            runTask { withContext(Dispatchers.IO) { client.downloadSharedFile(shared) } }
                        }) { Text("Download") }
                    }
                }

                HorizontalDivider(Modifier.padding(vertical = 14.dp))
                Text("Phone controls (local)", style = MaterialTheme.typography.titleLarge)
                Text("These controls run on this phone only. VICE does not send installed-app lists, battery details or clipboard content to the PC.")
                OutlinedButton(
                    onClick = { phoneInfo = phoneStatus(context) },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("Refresh phone status") }
                Text(phoneInfo, style = MaterialTheme.typography.bodySmall)
                OutlinedButton(
                    onClick = { installedApps = installedLaunchableApps(context) },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("Load launchable phone apps") }
                installedApps.forEach { app ->
                    Row(
                        Modifier.fillMaxWidth().padding(vertical = 2.dp),
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Column(Modifier.weight(1f)) {
                            Text(app.label, style = MaterialTheme.typography.bodyMedium)
                            Text(app.packageName, style = MaterialTheme.typography.bodySmall)
                        }
                        OutlinedButton(onClick = {
                            try {
                                context.startActivity(app.launchIntent)
                                status = "Opened ${app.label} on this phone."
                            } catch (e: Exception) {
                                status = "Could not open ${app.label}: ${e.message}"
                            }
                        }) { Text("Open") }
                    }
                }
                OutlinedButton(
                    onClick = {
                        val text = phoneStatus(context)
                        val clipboard = context.getSystemService(android.content.Context.CLIPBOARD_SERVICE) as ClipboardManager
                        clipboard.setPrimaryClip(ClipData.newPlainText("VICE phone status", text))
                        status = "Phone status copied to clipboard locally."
                    },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("Copy phone status") }

                HorizontalDivider(Modifier.padding(vertical = 14.dp))
                Text("Android notification access", style = MaterialTheme.typography.titleLarge)
                Text("Optional local notification access. Android requires you to enable VICE manually in Notification access settings. Each notification is encrypted locally with a fresh AES-GCM key wrapped by a biometric-authenticated Android Keystore key; viewing requires strong biometric verification and the decrypted list is hidden after 60 seconds. Content is never forwarded to the PC.")
                OutlinedButton(
                    onClick = {
                        context.startActivity(android.content.Intent("android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS"))
                    },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("Open Android notification access settings") }
                OutlinedButton(
                    enabled = !busy,
                    onClick = { viewLocalNotifications() },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("View locally captured notifications (biometric)") }
                localNotifications.forEach { Text(it, style = MaterialTheme.typography.bodySmall) }
                OutlinedButton(
                    onClick = {
                        try {
                            ViceNotificationStore.clear(context)
                            localNotifications = emptyList()
                            status = "Local notification history cleared."
                        } catch (error: Exception) {
                            status = "Could not clear encrypted notification history (${error.javaClass.simpleName})."
                        }
                    },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("Clear local notification history") }

                HorizontalDivider(Modifier.padding(vertical = 14.dp))
                OutlinedButton(
                    enabled = !busy && client.isPaired(),
                    onClick = { showUnpairConfirm = true },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("Unpair from PC (revoke access)") }
                OutlinedButton(
                    enabled = !busy && client.isPaired(),
                    onClick = { showLocalUnpairConfirm = true },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("Clear local credentials only (PC offline)") }

                Text("Companion emergency stop affects only the phone-to-PC companion API, not the separate Windows desktop stop. Security: TLS certificate pinning; one-use pairing code; Android Keystore token encryption; biometric-bound P-256 step-up signing for each app launch; HMAC and replay checks; one approval per app launch; bounded uploads with SHA-256 verification. No shell commands, arbitrary paths, remote file reads or deletes are exposed.")

                if (showUnpairConfirm) {
                    AlertDialog(
                        onDismissRequest = { showUnpairConfirm = false },
                        title = { Text("Revoke this phone's PC access?") },
                        text = { Text("VICE will revoke the server token and cancel this phone's pending actions. You will need to pair again to reconnect.") },
                        confirmButton = {
                            TextButton(
                                enabled = !busy,
                                onClick = {
                                    showUnpairConfirm = false
                                    scope.launch {
                                        busy = true
                                        try {
                                            val message = withContext(Dispatchers.IO) { client.unpairFromPc() }
                                            pendingAction = null
                                            apps = emptyList()
                                            sharedFiles = emptyList()
                                            pcInfo = ""
                                            status = message
                                        } catch (error: Exception) {
                                            status = error.message ?: "PC-side revocation failed; phone credentials were kept."
                                        } finally {
                                            busy = false
                                        }
                                    }
                                }
                            ) { Text("Revoke and unpair") }
                        },
                        dismissButton = {
                            TextButton(onClick = { showUnpairConfirm = false }) { Text("Cancel") }
                        }
                    )
                }
                if (showLocalUnpairConfirm) {
                    AlertDialog(
                        onDismissRequest = { showLocalUnpairConfirm = false },
                        title = { Text("Clear only this phone's credentials?") },
                        text = { Text("This does not revoke the PC-side token. Use only when the PC is offline, then revoke this device on the PC before considering it fully unpaired.") },
                        confirmButton = {
                            TextButton(
                                onClick = {
                                    showLocalUnpairConfirm = false
                                    try {
                                        client.unpairLocal()
                                        pendingAction = null
                                        apps = emptyList()
                                        sharedFiles = emptyList()
                                        pcInfo = ""
                                        status = "Local credentials cleared only. The PC-side token remains active until revoked on the PC."
                                    } catch (error: Exception) {
                                        status = error.message ?: "Could not clear local pairing credentials."
                                    }
                                }
                            ) { Text("Clear locally") }
                        },
                        dismissButton = {
                            TextButton(onClick = { showLocalUnpairConfirm = false }) { Text("Cancel") }
                        }
                    )
                }
            }
        }
    }
}
