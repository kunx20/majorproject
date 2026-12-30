import json

from app.services import retriever


def test_exact_topic_heading_is_prioritized_over_related_condition(
    tmp_path, monkeypatch
):
    embeddings_dir = tmp_path / "embeddings"
    embeddings_dir.mkdir()
    metadata = [
        {
            "chunk_id": 1,
            "section": "PREGNANCY INDUCED HYPERTENSION",
            "text": "Hypertension hypertension hypertension treatment complications.",
            "start_word": 0,
            "end_word": 6,
        },
        {
            "chunk_id": 2,
            "section": "HYPERTENSION",
            "text": "Hypertension treatment recommendations.",
            "start_word": 7,
            "end_word": 10,
        },
    ]
    (embeddings_dir / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    monkeypatch.setattr(retriever, "EMBEDDINGS_DIR", embeddings_dir)

    results = retriever.retrieve_top_chunks(
        "hypertension treatment",
        "unused.index",
        "metadata.json",
        top_k=2,
    )

    assert results[0]["section"] == "HYPERTENSION"
