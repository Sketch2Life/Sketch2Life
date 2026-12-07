from pathlib import Path


# Sentences the owner changed after the wording file was pinned (OWNER_DECISIONS_S4_20261203.md).
LATER_DECISIONS = (
    ("{name} thử lướt qua đám rong.", "{name} thử đi qua đám rong."),  # water-try.1
)


def test_s4_approved_sections_are_copied_byte_for_byte():
    root = Path(__file__).resolve().parents[4]
    approved = (root / 'features/FEAT-063-system-architecture-rearchitecture/plan/'
                'FALLBACK_WORDING_DRAFT_S4_20261203.md').read_bytes()
    templates = (root / 'deployment/modal/srs_v23/story_writer/fallback_templates.md').read_bytes()
    start = b'## air ('
    source = approved.split(start, 1)[1].split(b'## 2. Last resort', 1)[0]
    copied = templates.split(start, 1)[1].split(b'## Fixed values', 1)[0]
    for pinned, decided in LATER_DECISIONS:
        assert source.count(pinned.encode()) == 1
        source = source.replace(pinned.encode(), decided.encode())
    assert copied == source
