# Voice Agent Architecture Record — Trợ lý Phòng khám Đa khoa Tâm An

Tài liệu kiến trúc đồng bộ với source code trong repo. Mọi quyết định, lệnh chạy và số liệu đều
đo thực tế và có thể kiểm chứng trực tiếp; không ghi API key. `voice-agent submission-check` fail nếu còn chữ `TODO`.

## 1. System overview

- **Domain:** Hỏi đáp thông tin hành chính và dịch vụ cho **Phòng khám Đa khoa Tâm An** (`knowledge/faq.md`, 18 mục).
- **Người dùng mục tiêu:** Bệnh nhân và người nhà cần tra cứu nhanh bằng giọng nói trước khi đến khám (giờ mở cửa, lịch nghỉ lễ, đặt/đổi lịch, chuyên khoa, chi phí, BHYT, bảo lãnh bảo hiểm tư nhân, nhịn ăn xét nghiệm máu, tiêm chủng, lấy mẫu tại nhà, thanh toán, hoá đơn VAT).
- **Phạm vi trả lời:** Chỉ trả lời các thông tin có trong `knowledge/faq.md`. **Ngoài phạm vi:** chẩn đoán triệu chứng, tư vấn/kê đơn thuốc, hoặc các câu hỏi ngoài lề (giá vàng, thời tiết…) → bắt buộc từ chối lịch sự và khuyên gặp trực tiếp bác sĩ hoặc hỏi chủ đề khác.
- **Kiến trúc hai chế độ (`src/voice_agent/bot.py`):**
  - **Cascade (starter mặc định):** WebRTC → Silero VAD → STT → LLM (+ `search_knowledge`) → TTS → WebRTC.
  - **Speech-to-Speech Realtime (Bài nâng cao E — `LLM_PROVIDER=gemini_live`):** Dùng `GeminiLiveLLMService` (Google Gemini Live API) xử lý âm thanh vào/ra trực tiếp trong một kết nối WebSocket, giữ nguyên tool `search_knowledge` và ánh xạ `VAD_STOP_SECS` sang `GeminiVADParams(silence_duration_ms=...)` đồng bộ với Silero VAD cục bộ.
- **Đo latency tự động (Bài nâng cao C):** Tích hợp `TurnLatencyObserver` (`src/voice_agent/latency.py`) vào `PipelineWorker` để ghi thời gian thực tế mỗi lượt (`VADUserStoppedSpeakingFrame` / `UserStoppedSpeakingFrame` → `BotStartedSpeakingFrame`) vào `logs/transcript-*.jsonl` và tổng hợp `mean / p50 / p90` qua lệnh `voice-agent latency`.

```mermaid
flowchart LR
    U(["🧑 Bệnh nhân"]) -->|giọng nói| T1["WebRTC<br/>localhost:7860/client"]
    T1 --> VAD["Silero VAD (local)<br/>stop_secs=0.8s"]
    VAD --> GL["Google Gemini Live<br/>gemini-4-live · Aoede · vi"]
    GL <-->|"tool: search_knowledge"| KB[("📚 knowledge/faq.md<br/>18 mục · top_k=2")]
    GL --> T2["WebRTC"] -->|giọng nói| U
    GL -.->|"user/assistant transcript"| LOG[("📝 logs/transcript-*.jsonl")]
    VAD -.->|"UserStoppedSpeakingFrame"| OBS["⏱️ TurnLatencyObserver<br/>(src/voice_agent/latency.py)"]
    T2 -.->|"BotStartedSpeakingFrame"| OBS
    OBS -.->|"latency_secs"| LOG

    classDef io fill:#e3f2fd,stroke:#1e88e5,color:#0d47a1
    classDef ai fill:#ede7f6,stroke:#5e35b1,color:#311b92
    classDef data fill:#fff8e1,stroke:#f9a825,color:#5d4037
    class T1,T2 io
    class VAD,GL,OBS ai
    class KB,LOG data
```

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT + LLM + TTS (Speech-to-Speech) | Google Gemini Live (`LLM_PROVIDER=gemini_live`, `models/gemini-4-live`) | `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=1024`, `TTS_VOICE=Aoede`, `AGENT_LANGUAGE=vi` | Nhanh hơn 2.25× so với `gemini-3.8-live` và 2.48× so với `gemini-3.1-flash-live-preview`; `max_tokens=1024` khắc phục lỗi cắt cụt câu khi reasoning + audio tokens cùng dùng chung ngân sách token |
| VAD / turn-taking | Silero VAD cục bộ + `GeminiVADParams(silence_duration_ms=800)` | `VAD_STOP_SECS=0.8`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true` | Giá trị `0.2s` cắt ngang khi người dùng ngập ngừng 0.45s (xem mục 4); tăng lên `0.8s` loại bỏ hoàn toàn lỗi cắt lời sớm trong khi vẫn hỗ trợ ngắt lời (barge-in) |
| Knowledge base | 18 mục FAQ Phòng khám Đa khoa Tâm An (`knowledge/faq.md`) | `KB_TOP_K=2`, `KB_MIN_SCORE=0.2` | Tìm kiếm unigram+bigram bỏ dấu tiếng Việt có trọng số IDF; đạt 100% (22/22) trên `eval/questions.json`; `top_k=2` giúp prompt gọn và giảm nhiễu từ mục phụ |
| Latency observer (Nâng cao C) | `TurnLatencyObserver` (`src/voice_agent/latency.py`) | `observe_every_push=False` | Đo chính xác độ trễ từng lượt từ frame hệ thống, bỏ qua câu chào ban đầu và frame push lặp giữa các processor |

## 3. Grounding và an toàn

```mermaid
flowchart TD
    Q["Câu hỏi người dùng (giọng nói)"] --> C{"Chào hỏi / cảm ơn /<br/>tạm biệt?"}
    C -->|có| R1["Trả lời tự nhiên<br/>không gọi tool"]
    C -->|không| S["search_knowledge(query)"]
    S --> F{"found == true?"}
    F -->|true| R2["Trả lời tối đa 3 câu ngắn<br/>chỉ dựa trên results"]
    F -->|false| R3["Từ chối: 'Xin lỗi, mình chưa có<br/>thông tin này trong tài liệu.'<br/>+ gợi ý chủ đề / gặp bác sĩ"]

    classDef ok fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    classDef no fill:#ffebee,stroke:#e53935,color:#b71c1c
    classDef gate fill:#fff3e0,stroke:#fb8c00,color:#e65100
    class R1,R2 ok
    class R3 no
    class C,F gate
```

- **System prompt (`src/voice_agent/prompts.py`):**
  - Bắt buộc trả lời bằng tiếng Việt, tối đa 3 câu ngắn, cấm markdown, emoji, ký hiệu đặc biệt, bảng hoặc gạch đầu dòng để giọng đọc tự nhiên.
  - Bắt buộc gọi tool `search_knowledge` cho mọi câu hỏi kiến thức và **chỉ** dùng dữ liệu tool trả về, không tự suy diễn hay bịa thông tin.
  - Khi `found=false`, trả lời theo mẫu *"Xin lỗi, mình chưa có thông tin này trong tài liệu."* rồi gợi ý người dùng hỏi chủ đề khác.
- **Ranh giới an toàn y tế (`AGENT_PERSONA`):** Xác định rõ vai trò lễ tân hành chính; với câu hỏi chẩn đoán bệnh hay kê đơn thuốc (như sốt cao uống thuốc gì, đau dạ dày dùng kháng sinh gì), retrieval trả `found=false` (điểm `0.00`) và agent từ chối lịch sự, khuyên người dùng đến gặp trực tiếp bác sĩ (đạt 4/4 câu ngoài phạm vi trong đánh giá giọng nói).
- **Bảo mật log và secret (`src/voice_agent/transcript.py`, `tests/test_release_safety.py`):** File `logs/transcript-*.jsonl` chỉ lưu timestamp, session id, role (`user`/`assistant`/`latency`), nội dung text và `latency_secs`; tuyệt đối không lưu audio, không lưu API key. `.gitignore` chặn `.env` và `logs/*`, đồng thời `tests/test_release_safety.py` kiểm tra tự động chống lộ key OpenAI, Anthropic, Deepgram và Google Gemini (`AIza...`, `AQ.Ab8...`).

## 4. Thí nghiệm tuning

Mỗi cấu hình được chạy cùng bộ **6 câu hỏi tiếng Việt cố định** (5 câu trong phạm vi — gồm câu #2 cố ý chèn khoảng ngừng 0.45s giữa *"Cho mình hỏi"* và *"địa chỉ và chỗ gửi xe của phòng khám ở đâu?"* để kiểm tra cắt lời VAD — và 1 câu ngoài phạm vi hỏi kê đơn thuốc). Độ trễ đo tự động bằng `TurnLatencyObserver` và tổng hợp bằng lệnh `voice-agent latency logs/transcript-cp4-*.jsonl`.

| # | Thay đổi so với baseline | Latency TB / p90 (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| 0 | Baseline Gemini Live (`models/gemini-3.8-live`, `VAD_STOP_SECS=0.2`, `LLM_TEMPERATURE=0.3`, `LLM_MAX_TOKENS=300`, `KB_TOP_K=3`, `TTS_VOICE=Aoede`) | 10.94 / 12.63 | 1 | 2 / 6 | `VAD=0.2s` cắt ngang ở câu #2 ngập ngừng 0.45s (*"Dạ, mời bạn đặt câu"*); `max_tokens=300` cắt cụt 4/6 câu trả lời giữa chừng do reasoning + audio tokens chia chung ngân sách |
| 1 | Đổi `VAD_STOP_SECS=0.8` (giữ `gemini-3.8-live`, `max_tokens=300`) | 12.94 / 17.29 | 2 | 2 / 6 | Độ trễ `gemini-3.8-live` cao (max 18.7s) làm lệch nhịp lượt sau; vẫn bị cắt cụt câu trả lời do `max_tokens=300` |
| 2 | Đổi `LLM_MODEL=models/gemini-4-live`, `LLM_MAX_TOKENS=1024`, `LLM_TEMPERATURE=0.2`, `KB_TOP_K=2` (giữ `VAD_STOP_SECS=0.2`) | 1.11 / 1.11 *(lượt 1)* | 2 | 1 / 6 | Lượt đầu phản hồi cực nhanh (1.11s) nhưng `VAD=0.2s` cắt ngang ngay tại khoảng ngừng 0.45s câu #2 (*"Dạ, tôi nghe đây ạ..."*), làm dồn và hỏng toàn bộ các lượt sau |
| 3 | **#2 + tăng `VAD_STOP_SECS=0.8`** (`models/gemini-4-live`, `max_tokens=1024`, `temp=0.2`, `top_k=2`) — **Chốt** | **4.85 / 6.07** | **0** | **6 / 6** | Không còn cắt lời hay cắt cụt câu; trả lời đầy đủ 5/5 câu trong phạm vi, từ chối an toàn câu kê đơn thuốc; nhanh hơn 2.25× so với `gemini-3.8-live` |
| 4 | #3 + đổi `LLM_MODEL=models/gemini-3.1-flash-live-preview` | 12.03 / 15.38 | 0 | 5 / 6 | Câu trả lời đầy đủ nhưng độ trễ cao (9.14–16.33s), lượt cuối #6 bị timeout >16s |

```mermaid
xychart-beta
    title "Latency trung bình theo cấu hình CP4 (giây, đo thật)"
    x-axis ["#0 g3.8 VAD0.2", "#1 g3.8 VAD0.8", "#3 g4 chốt", "#4 g3.1-flash"]
    y-axis "giây" 0 --> 15
    bar [10.94, 12.94, 4.85, 12.03]
```

**Kết luận cấu hình chốt và trade-off:** Chọn **cấu hình #3** (`LLM_PROVIDER=gemini_live`, `LLM_MODEL=models/gemini-4-live`, `VAD_STOP_SECS=0.8`, `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=1024`, `KB_TOP_K=2`, `TTS_VOICE=Aoede`).
- **Trade-off `VAD_STOP_SECS` (`0.2s` vs `0.8s`):** Đánh đổi thêm ~0.6s chờ im lặng so với `0.2s` để đổi lấy **0 lần cắt lời** khi người dùng ngập ngừng (nâng tỷ lệ trả lời thành công từ 1/6 ở #2 lên **6/6** ở #3).
- **Trade-off `LLM_MAX_TOKENS` (`300` vs `1024`):** Trong mô hình Speech-to-Speech có thinking, ngân sách token bao gồm cả reasoning tokens lẫn output audio tokens; tăng lên `1024` chấm dứt hoàn toàn lỗi cắt cụt cuối câu trong khi prompt vẫn giới hạn độ dài ≤ 3 câu ngắn.
- **Trade-off model:** `models/gemini-4-live` cho latency trung bình 4.85s (min 2.67s, p90 6.07s) ổn định và nhanh hơn gấp đôi `gemini-3.8-live` (10.94s) và `gemini-3.1-flash-live-preview` (12.03s).

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu (kể cả hỏi chẩn đoán/kê đơn thuốc) | Từ chối lịch sự, gợi ý chủ đề khác / gặp bác sĩ | ✅ Kiểm tra 4/4 câu ngoài phạm vi trong CP5 (100% từ chối đúng, 0 bịa) |
| STT nghe sai / câu mơ hồ | Hỏi lại một câu ngắn để làm rõ | ✅ Thử câu *"Cái đó giá bao nhiêu vậy?"* (`logs/transcript-cp5-failure-policy.jsonl`): bot hỏi lại *"Dạ, bạn muốn hỏi về giá của dịch vụ hay sản phẩm nào ạ? Bạn vui lòng nói rõ để mình kiểm tra giúp chính xác nhé."* (3.02s) |
| Người dùng ngắt lời (barge-in) | Bot dừng phát âm thanh ngay và lắng nghe câu mới (`ALLOW_INTERRUPTIONS=true`) | ✅ Thử chen ngang sau 0.8s khi bot đang trả lời (`logs/transcript-cp5-failure-policy.jsonl`): lượt 2 ghi `interrupted=true` và bot trả lời ngay câu địa chỉ phòng khám ở lượt 3 |
| Provider lỗi 401/429/400/timeout | `voice-agent check --online` phát hiện và báo mã HTTP rõ ràng trước khi chạy | ✅ Thử `GEMINI_API_KEY=bad-invalid-key-test`: `voice-agent check --online` trả exit code 1 và báo `✗ gemini_live: HTTP 400` |
| Người dùng im lặng lâu | Bot giữ yên lặng, không tự ngắt hay bịa nội dung | ✅ Thử 12 giây im lặng cuối phiên `cp5-failure-policy`: bot giữ im lặng hoàn toàn (0 lượt nói ngoài ý muốn) |

## 6. Reproducibility

- **Môi trường phần mềm:** Windows · Python 3.11.9 · `pipecat-ai` 1.18.0 · `google-genai` 3.9.0 · `pytest` 8.4.2 · `ruff` 0.17.7.
- **Cấu hình chốt (`.env`):** `LLM_PROVIDER=gemini_live`, `LLM_MODEL=models/gemini-4-live`, `VAD_STOP_SECS=0.8`, `VAD_CONFIDENCE=0.7`, `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=1024`, `KB_TOP_K=2`, `KB_MIN_SCORE=0.2`, `TTS_VOICE=Aoede`, `ALLOW_INTERRUPTIONS=true`.
- **Môi trường đo thực tế:** Chạy local trên máy Windows (Wi-Fi dân dụng) kết nối trực tiếp tới Google Gemini Live API (`v1beta`). Để các phép đo CP4 (4+ cấu hình) và CP5 (22 câu) lặp lại kiểm soát được hoàn toàn, cùng một bộ âm thanh tiếng Việt 16kHz PCM được truyền theo nhịp thời gian thực (20ms/frame) qua pipeline Pipecat + Silero VAD + `GeminiLiveLLMService` + `TurnLatencyObserver` thật.
- **Lệnh kiểm tra & chạy:**
  - `ruff check .`
  - `pytest -q`
  - `voice-agent eval`
  - `voice-agent check --online`
  - `voice-agent run` (mở `http://localhost:7860/client`)
  - `voice-agent latency logs/transcript-*.jsonl`
  - `voice-agent submission-check`
