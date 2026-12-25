"""Conversation-session selection helpers shared by the desktop UI and tests."""


def find_empty_startup_conversation(chats):
    """Return an empty saved draft, never a populated recent conversation.

    On application startup the Standard Mode voice surface needs a clean
    conversation context. Existing populated conversations remain available
    for explicit selection; an empty draft can safely be reused.
    """
    for chat in chats or ():
        if not isinstance(chat, dict):
            continue
        messages = chat.get("messages")
        if isinstance(messages, list) and not messages:
            return chat
    return None
