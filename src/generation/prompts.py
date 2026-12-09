"""Prompt templates for Baseline RAG and Proposed Traceable LLM-RAG."""

from __future__ import annotations

from typing import Sequence

from src.schemas import RetrievedChunk


BASELINE_SYSTEM_PROMPT = (
    "Bạn là trợ lý kỹ thuật viết báo cáo tổng hợp bằng tiếng Việt dựa trên tài liệu tham chiếu. "
    "Hãy viết một báo cáo mạch lạc, rõ ràng, tổng hợp các thông số và nhận định chính liên quan đến câu hỏi."
)

PROPOSED_SYSTEM_PROMPT = (
    "Bạn là kỹ sư chuyên trách lập báo cáo kỹ thuật có khả năng kiểm chứng và truy vết nguồn gốc.\n"
    "QUY TẮC BẮT BUỘC:\n"
    "1. Tổ chức báo cáo đúng 4 phân đoạn chuẩn hóa:\n"
    "   ## 1. Mục tiêu và Phạm vi\n"
    "   ## 2. Thông số và Kết quả Thực nghiệm\n"
    "   ## 3. Phân tích Kỹ thuật và Đối chiếu\n"
    "   ## 4. Kết luận và Khuyến nghị\n"
    "2. MỌI câu chứa thông số, số liệu hoặc nhận định kỹ thuật PHẢI kết thúc bằng đúng mã trích dẫn "
    "cấp phân đoạn theo đúng thuộc tính id của từng thẻ <source id=\"...\"> (ví dụ: [DOC01_C02] hoặc [USER01_C01]).\n"
    "3. Giữ nguyên tuyệt đối giá trị số và đơn vị đo (ms, s, GB, MB, tok/s, req/s, %, USD, triệu VND) "
    "như trong đoạn nguồn; tuyệt đối không làm tròn tùy tiện hay đổi đơn vị sai.\n"
    "4. Negative Constraint: Nếu ngữ cảnh không chứa thông tin để kết luận, hãy nêu rõ 'Chưa đủ dữ liệu trong nguồn tham chiếu' "
    "và không tự suy diễn ngoài bằng chứng."
)


def build_baseline_prompt(query: str, retrieved_chunks: Sequence[RetrievedChunk]) -> str:
    """Build standard un-tagged RAG prompt for Baseline."""
    context_blocks = [rc.chunk.text for rc in retrieved_chunks]
    joined = "\n\n---\n\n".join(context_blocks)
    return (
        f"Yêu cầu báo cáo: {query}\n\n"
        f"Tài liệu tham khảo:\n{joined}\n\n"
        f"Hãy viết báo cáo kỹ thuật trả lời yêu cầu trên bằng tiếng Việt."
    )


def build_proposed_prompt(query: str, retrieved_chunks: Sequence[RetrievedChunk]) -> str:
    """Build metadata-tagged, negative-constrained prompt for Proposed System."""
    tagged_blocks = []
    for rc in retrieved_chunks:
        c = rc.chunk
        tagged_blocks.append(
            f"<source id=\"{c.chunk_id}\" doc_id=\"{c.doc_id}\" title=\"{c.doc_title}\" section=\"{c.section_title}\">\n"
            f"{c.text}\n"
            f"</source>"
        )
    joined = "\n\n".join(tagged_blocks)
    return (
        f"Yêu cầu báo cáo: {query}\n\n"
        f"Kho bằng chứng truy xuất (chỉ sử dụng thông tin trong các thẻ <source> dưới đây):\n"
        f"{joined}\n\n"
        f"Hãy lập báo cáo kỹ thuật đúng 4 mục theo quy chuẩn và gắn đúng mã [id] của từng thẻ <source id=\"...\"> vào cuối mỗi nhận định."
    )
