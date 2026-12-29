"""Shop email reader: delivery emails from shops, read by a local AI model.

Carrier emails (nodes/carriers/) are read with fixed rules. Everything else
can't be: every shop words it differently. So these three nodes hand the
email to an AI Task entity (e.g. a local model with no Home Assistant tools)
and check what comes back:

    Email --> looks_like_delivery --> build_request --> [AI Task] --> to_notice --> Notice
              (skip sign-in codes,     (fixed fields,                 (checks every field,
               newsletters, ...)        email marked as data)          drops anything made up)

The email text is untrusted: anyone can send to the mailbox. The model only
fills in a form, and to_notice() accepts nothing it can't check against the
email or the parcel list. The worst a misread can do is a wrong or missing
nudge; the gate still needs a person to tap.
"""
