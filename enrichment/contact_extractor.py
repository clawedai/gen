"""Contact Extractor — regex scan for emails and phones from all collected text."""
from __future__ import annotations
import re
from dataclasses import dataclass


@dataclass
class Contact:
    email: str = ""
    phone: str = ""
    phone_type: str = ""  # business | personal | unknown
    source: str = ""  # node_id where it was found


class ContactExtractor:
    """
    Scans all collected text for emails and phone numbers.
    Returns unique contacts per lead.
    """

    EMAIL_RE = re.compile(
        r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"
    )
    PHONE_RE = re.compile(
        r"(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{1,4}\)?[-.\s]?)?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}"
    )

    def extract(self, all_text: str) -> list[Contact]:
        contacts = []
        seen_emails = set()
        seen_phones = set()

        # Business indicators
        business_keywords = ["business", "work", "office", "sales", "corp", "llc", "ltd", "inc", "company"]
        personal_keywords = ["personal", "mobile", "cell", "home"]

        for line in all_text.split("\n"):
            # Emails
            for email in self.EMAIL_RE.findall(line):
                norm = email.lower()
                if norm not in seen_emails:
                    seen_emails.add(norm)
                    contacts.append(Contact(email=norm, source="body_scan"))

            # Phones
            for phone in self.PHONE_RE.findall(line):
                clean = re.sub(r"[^\d\+]", "", phone)
                if len(clean) < 7 or len(clean) > 15:
                    continue
                if clean not in seen_phones:
                    seen_phones.add(clean)
                    phone_type = "unknown"
                    if any(kw in line.lower() for kw in business_keywords):
                        phone_type = "business"
                    elif any(kw in line.lower() for kw in personal_keywords):
                        phone_type = "personal"
                    contacts.append(Contact(phone=clean, phone_type=phone_type, source="body_scan"))

        return contacts
