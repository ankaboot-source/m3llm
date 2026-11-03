"""Pure kernel for the Vision Router filter (issue #244 P1.2 / AC-3).

Zero OWUI imports, zero OWUI dunder params. The OWUI shell (Filter class
+ Valves) lives in vision_router.py and delegates here.
"""


def has_image_content(messages: list) -> bool:
    """Return True if any message in *messages* contains an ``image_url``
    content part.

    OpenWebUI sends image uploads as multipart content:
    ``content: [{"type": "text", ...}, {"type": "image_url", "image_url": {"url": "data:..."}}]``
    Text-only messages send ``content`` as a plain string. We check every
    message (not just the latest user turn) so that images in conversation
    history are also detected.
    """
    for msg in messages:
        content = msg.get("content")
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "image_url":
                    return True
    return False


def maybe_rewrite_model(body: dict, *, enabled: bool, vision_model: str) -> bool:
    """Rewrite ``body["model"]`` to *vision_model* when the request carries
    an image. Returns True iff the model was rewritten.

    Mirrors the legacy ``Filter.inlet`` semantics exactly:
    - disabled → no rewrite;
    - already targeting the vision model → idempotent no rewrite;
    - no image content anywhere in the messages → no rewrite.
    """
    if not enabled:
        return False

    # Idempotency: don't rewrite if already targeting the vision model.
    if body.get("model") == vision_model:
        return False

    # Only rewrite when the request actually carries an image.
    if not has_image_content(body.get("messages", [])):
        return False

    body["model"] = vision_model
    return True
