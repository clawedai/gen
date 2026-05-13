"""Enrichment Worker — QThread orchestrator for the full pipeline."""
from __future__ import annotations
from PySide6.QtCore import QThread, Signal
from .discovery_engine import DiscoveryEngine
from .extractor import Extractor
from .contact_extractor import ContactExtractor


class EnrichWorker(QThread):
    """Orchestrates: Discovery → Extract → Contacts.
    ICP filtering is NOT run here — it runs on demand via 'Check for ICP Match'."""
    progress = Signal(str)
    result_ready = Signal(dict)  # {comment_id, nodes_found, text_length, collected_text, contacts}
    error = Signal(str)

    def __init__(
        self,
        comment_id: str,
        platform: str,
        ig_profile_url: str = "",
        li_profile_url: str = "",
        cookies: dict | None = None,
        max_depth: int = 3,
        vpn: bool = False,
    ):
        super().__init__()
        self.comment_id = comment_id
        self.platform = platform
        self.ig_profile_url = ig_profile_url
        self.li_profile_url = li_profile_url
        self.cookies = cookies
        self.max_depth = max_depth
        self.vpn = vpn

    def run(self):
        try:
            self.progress.emit("Starting discovery...")
            engine = DiscoveryEngine(
                cookies=self.cookies,
                max_depth=self.max_depth,
                vpn=self.vpn,
            )
            nodes = engine.run(
                ig_profile_url=self.ig_profile_url,
                li_profile_url=self.li_profile_url,
            )

            self.progress.emit(f"Discovery complete — {len(nodes)} nodes found. Extracting text...")

            extractor = Extractor(cookies=self.cookies, vpn=self.vpn)
            all_text_map = extractor.extract_all(nodes)
            all_text = "\n\n".join(all_text_map.values())

            self.progress.emit("Text extracted. Extracting contacts...")

            contact_extractor = ContactExtractor()
            contacts = contact_extractor.extract(all_text)

            self.progress.emit(f"Enrichment complete — {len(contacts)} contacts found.")

            self.result_ready.emit({
                "comment_id": self.comment_id,
                "platform": self.platform,
                "nodes_found": len(nodes),
                "text_length": len(all_text),
                "collected_text": all_text,
                "li_profile_url": self.li_profile_url,
                "contacts": [
                    {"email": c.email, "phone": c.phone, "phone_type": c.phone_type}
                    for c in contacts
                ],
            })
        except Exception as e:
            self.error.emit(f"Enrichment failed: {e}")
