"""Advanced tests for RAG chunker covering edge cases."""

from app.services.rag.chunker import chunk_text


class TestChunkTextEdgeCases:
    def test_single_sentence_under_max(self):
        chunks = chunk_text("这是一句话。", max_chars=50)
        assert len(chunks) == 1
        assert chunks[0].content == "这是一句话。"

    def test_empty_string(self):
        assert chunk_text("") == []

    def test_whitespace_only(self):
        assert chunk_text("   ") == []

    def test_no_sentence_boundaries(self):
        text = "一段没有句号的连续文本"
        chunks = chunk_text(text, max_chars=50)
        assert len(chunks) >= 1
        assert chunks[0].content.strip() == text

    def test_long_sentence_exceeds_max(self):
        text = "这" * 200
        chunks = chunk_text(text, max_chars=50, overlap_chars=10)
        assert len(chunks) > 1
        for chunk in chunks:
            assert len(chunk.content) <= 60

    def test_multiple_sentences_with_overlap(self):
        text = "第一句话。第二句话。第三句话。第四句话。第五句话。"
        chunks = chunk_text(text, max_chars=15, overlap_chars=5)
        assert len(chunks) >= 2
        for i, chunk in enumerate(chunks):
            assert chunk.chunk_index == i

    def test_chunk_indices_sequential(self):
        text = "句子一。句子二。句子三。句子四。句子五。"
        chunks = chunk_text(text, max_chars=10, overlap_chars=3)
        for i, chunk in enumerate(chunks):
            assert chunk.chunk_index == i

    def test_mixed_punctuation(self):
        text = "问题一？回答一！说明一。结论一；"
        chunks = chunk_text(text, max_chars=100)
        assert len(chunks) >= 1

    def test_start_end_char_progression(self):
        text = "A" * 50 + "。" + "B" * 50 + "。" + "C" * 50 + "。"
        chunks = chunk_text(text, max_chars=60, overlap_chars=10)
        assert len(chunks) >= 2
        assert chunks[0].start_char == 0
