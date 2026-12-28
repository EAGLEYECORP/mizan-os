"""Arabic/French normalization with exact original offsets."""

from mizan_os.domain.normalization import (
    detect_lang, fts_query, normalize, normalize_with_map, snippet, tokenize_with_offsets,
)


def test_arabic_folding_keeps_original_offsets():
    original = "المحكمة"
    norm, mapping = normalize_with_map(original)
    assert norm == "المحكمه"
    assert mapping == list(range(len(original)))
    # ta marbuta ends at original index 6
    assert "".join(original[i] for i in mapping) == original


def test_diacritics_and_tatweel_do_not_invent_characters():
    original = "الـمَحْكَمَة"
    norm, mapping = normalize_with_map(original)
    assert "ـ" not in norm and "َ" not in norm
    assert norm == "المحكمه"
    assert max(mapping) == len(original) - 1


def test_token_offsets_point_into_original_text():
    original = "La requête est déposée — الطلب مُودَع"
    tokens = tokenize_with_offsets(original, "fr")
    values = {token.value: (token.start, token.end) for token in tokens}
    # Tokens are normalized for indexing; offsets still point into the original string.
    assert values["requete"] == (3, 10)
    assert original[values["requete"][0]:values["requete"][1]] == "requête"
    assert original[values["deposee"][0]:values["deposee"][1]] == "déposée"
    assert any("طلب" in token.value for token in tokens)


def test_query_normalization_and_detection():
    assert normalize("Échéance") == "echeance"
    assert detect_lang("Comment déposer une requête ?") == "fr"
    assert detect_lang("كيف أودع الطلب؟") == "ar"
    assert '"dossier"' in fts_query("Le dossier", "fr")


def test_snippet_uses_source_text_not_normalized_text():
    original = "La requête SYNTHÉTIQUE doit être déposée au greffe."
    assert snippet(original, "SYNTHETIQUE", "fr") == original
