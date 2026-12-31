# Canonical application catalogue

The desktop application launcher uses vice.app_catalog as its independent
application inventory and resolver. It does not call the legacy
vice.apps.discover_application_records pipeline or vice.application_resolver
for application discovery, matching, or identity. The legacy resolver remains
available for the separate Gaming Mode workflow until that subsystem is
deliberately migrated.

## Data flow

1. **Source collection**
   - Windows Start Apps / AUMIDs for packaged applications.
   - Start Menu shortcuts, with their actual targets resolved through Windows
     Shell COM.
   - Uninstall registry entries with a verified DisplayIcon executable.
   - Windows App Paths registrations.
   - Explicit Windows shell applications and known folders.
2. **Identity enrichment**
   - Package AUMID.
   - Canonical executable path.
   - Executable product name and company metadata.
   - Exact display name plus normalized publisher, only when product metadata
     does not contradict the grouping.
   - Explorer shell destinations are keyed by destination, never by the shared
     explorer.exe host process.
3. **Canonicalization**
   - Union-find groups source records into one application.
   - All verified launch methods are retained on that canonical record.
   - A deterministic launch target is selected by source/target priority.
   - Conflicting product identities are not merged merely because names or
     publishers happen to match.
4. **Matching**
   - Exact installed display names outrank aliases.
   - Built-in aliases are attached to canonical applications.
   - User aliases are persisted in the existing vice_app_aliases config
     setting; legacy path/AUMID alias keys are read during migration.
   - Publisher/source/version metadata is never a global search alias.
   - Ambiguity is raised only between distinct canonical application IDs.
5. **Execution**
   - The catalogue returns a canonical record and selected launch command.
   - WindowsActionBroker continues to create the existing one-use
     PolicyBroker proposal, require the existing approval, honor Emergency
     Stop, and use the existing verified action executor.
   - Canonical IDs remain 64-character SHA-256 values so the existing
     APP_LAUNCH UI handoff contract is preserved.

## Safety and compatibility

- Discovery is bounded; it does not recursively scan arbitrary drives.
- Executables must exist and resolve to non-symlink files.
- Packaged apps are launched through their registered AUMID.
- Shell folders are keyed by their target destination.
- Application aliases remain separate from Games; Gaming Mode retains its
  existing inventory and launch pipeline.
- Existing chat/voice approval, task-plan, cancellation, action verification,
  and emergency-stop flows are not bypassed.

## Required validation

tests/test_app_catalog.py includes canonical identity tests for the reported
Chrome, Notepad, Control Panel, File Explorer, Calculator, Photos, Microsoft
Store, and Paint duplicates; it also checks publisher false matches, AUMID
handling, Explorer host collisions, alias migration, ambiguity, and approval
handoff identity compatibility.

CI validation is necessary but not sufficient. Windows acceptance must still
confirm that the user's installed inventory produces one canonical record for
each application and that the selected launch target actually opens it.
