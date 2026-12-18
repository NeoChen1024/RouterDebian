"""Compare the comments of the firewall filter rules of an export with the comments of nftables files.

The lab check (lab/check-cases.py) finds the nftables rule of a RouterOS rule by its comment. A comment that the
translation changes, even by one character, makes the check report a correct rule as failed.
"""

import re

from routerdebian.rsc import Export

FILTER_MENUS = ("/ip firewall filter", "/ipv6 firewall filter")

# nftables has no escape in a quoted string, so a comment ends at the next double quote.
_NFT_COMMENT = re.compile(r'\bcomment\s+"([^"]*)"')


def nft_comments(text: str) -> list[str]:
    """The comments of the rules, chains and sets in an nftables file or in the output of ``nft list ruleset``."""
    return _NFT_COMMENT.findall(text)


def compare(export: Export, nft_texts: list[str]) -> dict:
    """Comments of enabled filter rules that no nftables text has verbatim, and nftables comments that the export
    does not have. A disabled rule is not translated, so its comment is not required."""
    have: set[str] = set()
    for text in nft_texts:
        have.update(nft_comments(text))
    wanted: dict[str, list[dict]] = {}
    for c in export.commands:
        comment = c.get("comment")
        if c.path in FILTER_MENUS and c.verb == "add" and comment and c.get("disabled") != "yes":
            wanted.setdefault(comment, []).append({"menu": c.path, "line": c.line})
    missing = [{"comment": text, "rules": rules} for text, rules in wanted.items() if text not in have]
    all_export = {c.get("comment") for c in export.commands if c.get("comment")}
    extra = sorted(text for text in have if text not in all_export)
    return {"export_comments": len(wanted), "missing": missing, "extra": extra}
