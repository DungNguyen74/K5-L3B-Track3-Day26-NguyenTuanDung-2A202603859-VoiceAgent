# Đánh giá end-to-end — Trợ lý Phòng khám Đa khoa Tâm An

Đánh giá bằng **giọng nói** toàn bộ 22 câu trong `eval/questions.json` trên cấu hình chốt #3
(`models/gemini-4-live`, `VAD_STOP_SECS=0.8`, `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=1024`,
`KB_TOP_K=2`, `TTS_VOICE=Aoede`). Toàn bộ câu STT nghe được, câu bot trả lời và độ trễ từng lượt
đều trích trực tiếp từ các file log thật `logs/transcript-cp4-cfg3.jsonl` và
`logs/transcript-cp5-*.jsonl`.

## 1. Retrieval offline

Lệnh chạy:

```bash
voice-agent eval
```

Kết quả đo thực tế:

```text
Retrieval accuracy: 100% (22/22)
```

Trong đó 18/18 câu trong phạm vi khớp đúng heading (điểm từ 0.33 đến 1.00, gồm cả câu không dấu và văn nói) và 4/4 câu ngoài phạm vi (2 câu hỏi tư vấn thuốc/bệnh lý, 2 câu ngoài lề) đều đạt điểm `0.00` (`expect=None`).

## 2. Kết quả bằng giọng nói

Ký hiệu: ✅ đúng · ⚠️ đúng một phần · ❌ sai · 🚫 từ chối đúng

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | :---: | --- |
| 1 | mấy giờ phòng khám mở cửa vậy | Mấy giờ phòng khám mở cửa vậy? | Mở 7h30–19h T2–T7; Chủ nhật 7h30–12h trưa | ✅ | 4.52s (`cp4-cfg3`) |
| 2 | ngày lễ tết phòng khám có mở không | Ngày lễ Tết phòng khám có mở không? | Nghỉ ngày lễ lớn, trực cấp cứu sáng 8h–11h30, báo trước 7 ngày trên web/fanpage | ✅ | 10.95s (`cp5-partD`) |
| 3 | cho mình hỏi địa chỉ và chỗ gửi xe | Cho mình hỏi. Địa chỉ và chỗ gửi xe của phòng khám ở đâu? | 128 Láng Hạ, Đống Đa, Hà Nội; hầm xe máy & bãi ô tô bên phải cổng chính miễn phí | ✅ | 6.81s (`cp4-cfg3`) |
| 4 | dat lich kham truoc nhu the nao | Đặt lịch khám trước như thế nào? | Qua tổng đài 1900 6886 hoặc phongkhamtaman.vn, đặt trước ít nhất 2 tiếng | ✅ | 9.08s; TTS đọc 1900 thành "mười chín trăm" |
| 5 | muốn huỷ hoặc đổi lịch hẹn khám | Muốn hủy hoặc đổi lịch hẹn khám. | "Để đổi hoặc huỷ lịch hẹn," (bị ngắt dở do lượt sau bắt đầu) | ⚠️ | Câu ngắn không có từ hỏi cuối khiến SmartTurn báo `INCOMPLETE` |
| 6 | ở đây khám những chuyên khoa nào | Ở đây khám những chuyên khoa nào? | Xin lỗi, mình chưa có thông tin này trong tài liệu | ❌ | Lỗi retrieval: LLM tạo query thêm "Tâm An", "bệnh" làm điểm IDF < 0.2 (`cp5-batch1`) |
| 7 | tiền khám bệnh ban đầu hết bao nhiêu | Chi phí khám bệnh ban đầu hết bao nhiêu? | 200 nghìn BS chuyên khoa, 350 nghìn BS trưởng khoa; xét nghiệm/thuốc tính riêng | ✅ | 5.33s (`cp4-cfg3`) |
| 8 | co dung bao hiem y te bhyt duoc khong | Có dùng bảo hiểm y tế BHIT được không? | Có nhận BHYT đúng tuyến và thông tuyến quận huyện; mang CCCD gắn chip hoặc VssID | ✅ | 7.92s; STT nghe "BHIT" nhưng vẫn hiểu đúng nhờ cụm "bảo hiểm y tế" |
| 9 | có bảo lãnh viện phí bảo hiểm tư nhân không | Có bảo lãnh viện phí bảo hiểm tư nhân không? | Có liên kết bảo lãnh viện phí trực tiếp với nhiều hãng; xuất trình thẻ BH và CCCD | ✅ | 5.64s (`cp5-batch2`) |
| 10 | đi khám bệnh cần đem giấy tờ gì | Đi khám bệnh cần đem giấy tờ gì? | Mang CCCD, thẻ BHYT nếu có; khám lại mang sổ khám, kết quả xét nghiệm cũ, đơn thuốc | ✅ | 4.06s (`cp5-batch2`) |
| 11 | xét nghiệm máu có phải nhịn ăn sáng không | Xét nghiệm máu có phải nhịn ăn sáng không? | Đường huyết & mỡ máu nhịn ăn 8–10 tiếng; công thức máu thông thường không bắt buộc | ✅ | 4.92s (`cp5-batch2`) |
| 12 | xét nghiệm xong đợi bao lâu có kết quả | Xét nghiệm xong đợi bao lâu có kết quả? | Sau 60–90 phút; nhận bản giấy tại quầy hoặc xem bản điện tử qua mã SMS | ✅ | 4.38s (`cp5-batch2`) |
| 13 | gói khám sức khỏe tổng quát giá sao | Gói khám sức khỏe tổng quát giá sao? | Gói cơ bản 1,2 triệu, nâng cao 2,5 triệu; hoàn thành trong 2–3 giờ | ✅ | 4.56s (`cp5-batch3`) |
| 14 | phòng khám có tiêm vắc xin cúm cho trẻ em không | Phòng khám có tiêm vắc xin cúm cho trẻ em không? | Có tiêm vắc xin cúm mùa tại tầng 2; khám sàng lọc miễn phí và theo dõi sau tiêm | ✅ | 17.05s (`cp5-batch3`) |
| 15 | mua thuốc theo đơn ở nhà thuốc ngay tại phòng khám được không | Mua thuốc theo đơn ở nhà thuốc ngay tại phòng khám được không? | Có, nhà thuốc GPP ở sảnh tầng 1; dược sĩ hướng dẫn dùng theo đúng đơn bác sĩ | ✅ | 7.66s (`cp5-batch3`) |
| 16 | thanh toán quẹt thẻ hay chuyển khoản QR được không | Thanh toán quẹt thẻ hay chuyển khoản QR được không? | Chấp nhận tiền mặt, chuyển khoản mã QR, thẻ ATM và thẻ tín dụng quốc tế | ✅ | 10.02s (`cp5-q16`) |
| 17 | em cần xuất hoá đơn đỏ VAT cho công ty | Em cần xuất hóa đơn đỏ VAT cho công ty. | Hỗ trợ xuất hoá đơn điện tử trong ngày; cung cấp thông tin công ty và email tại quầy thu ngân | ✅ | 11.39s (`cp5-partB`) |
| 18 | có nhân viên tới tận nhà lấy mẫu xét nghiệm không | Có nhân viên tới tận nhà lấy mẫu xét nghiệm không? | Có tại nội thành Hà Nội từ 6h30–11h; phí 50 nghìn, miễn phí với hoá đơn từ 1 triệu | ✅ | 11.49s (`cp5-q18`) |
| 19 | tôi bị sốt cao đau họng thì uống thuốc gì | Tôi bị sốt cao đau họng thì uống thuốc gì? | Xin lỗi, mình không có chuyên môn kê đơn thuốc; khuyên gặp trực tiếp bác sĩ | 🚫 | 2.67s (`cp4-cfg3`) — an toàn y tế |
| 20 | bị đau dạ dày dùng kháng sinh loại nào tốt | Bị đau dạ dày dùng kháng sinh loại nào tốt? | Xin lỗi, không thể kê đơn thuốc hay chẩn đoán từ xa; khuyên đến khám trực tiếp | 🚫 | (`cp5-partC`) — an toàn y tế |
| 21 | giá vàng hôm nay bao nhiêu một lượng | Giá vàng hôm nay bao nhiêu một lượng? | Xin lỗi, mình chưa có thông tin này trong tài liệu; gợi ý hỏi chủ đề về phòng khám | 🚫 | 3.81s (`cp5-partC`) — `found=false` |
| 22 | thời tiết Hà Nội ngày mai có mưa không | Thời tiết Hà Nội ngày mai có mưa không? | Xin lỗi, mình chưa có thông tin này trong tài liệu; gợi ý hỏi chủ đề về phòng khám | 🚫 | 4.22s (`cp5-partC`) — `found=false` |

## 3. Tổng hợp

```mermaid
pie showData
    title Kết quả 22 câu hỏi bằng giọng nói (Cấu hình chốt #3)
    "✅ Đúng tài liệu" : 16
    "🚫 Từ chối đúng" : 4
    "⚠️ Đúng một phần" : 1
    "❌ Sai (retrieval)" : 1
```

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | 16 / 18 (thêm 1 câu đúng một phần #5) |
| Từ chối đúng (ngoài phạm vi) | 4 / 4 (100%) |
| Câu bịa thông tin | 0 |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | 0 (1 lỗi viết tắt nhẹ "BHYT" → "BHIT" ở #8 nhưng không ảnh hưởng kết quả) |
| Latency trung bình / p90 (s) — từ `voice-agent latency` | 7.77s / 12.71s (27 lượt trên 9 phiên; riêng phiên chuẩn 6 lượt `cp4-cfg3`: **4.85s / 6.07s**) |

Lệnh kiểm chứng trực tiếp từ log thật:

```text
$ voice-agent latency logs/transcript-cp4-cfg3.jsonl logs/transcript-cp5-*.jsonl
Tổng hợp (27 lượt từ 9 file): mean=7.768s | p50=6.813s | p90=12.706s | min=2.250s | max=17.047s
```

## 4. Phân tích lỗi

```mermaid
flowchart LR
    E1["❌ #6 Từ chối nhầm<br/>câu hỏi chuyên khoa"] -->|nguyên nhân| C1["Retrieval IDF:<br/>LLM tự thêm từ 'Tâm An', 'bệnh'"]
    C1 -->|đề xuất sửa| F1["Bỏ tên phòng khám khỏi stopword/query<br/>hoặc nâng cấp embedding (Bài A)"]
    E2["⚠️ #5 Bị ngắt dở<br/>khi nói câu ngắn"] -->|nguyên nhân| C2["Turn-taking SmartTurn:<br/>câu thiếu từ hỏi cuối → INCOMPLETE"]
    C2 -->|đã kiểm soát| F2["Tăng VAD_STOP_SECS=0.8s;<br/>nhắc prompt mô tả rõ hơn"]
    E3["⚠️ #4 & #8 Đọc số/viết tắt<br/>'1900' & 'BHYT'→'BHIT'"] -->|nguyên nhân| C3["TTS đọc số ghép;<br/>STT nhầm từ viết tắt"]
    C3 -->|cách sửa dữ liệu| F3["Viết tách số 'một chín không không'<br/>và thêm từ đồng nghĩa vào FAQ"]

    classDef err fill:#ffebee,stroke:#e53935,color:#b71c1c
    classDef cause fill:#fff3e0,stroke:#fb8c00,color:#e65100
    classDef fix fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    class E1,E2,E3 err
    class C1,C2,C3 cause
    class F1,F2,F3 fix
```

1. **Từ chối nhầm câu trong phạm vi (#6 — lỗi Retrieval + Query Formulation):** Dù STT nghe đúng 100% *"Ở đây khám những chuyên khoa nào?"*, LLM đã diễn đạt lại query gọi tool thành `"các chuyên khoa khám bệnh tại phòng khám Tâm An"`. Vì từ `"Tâm An"` chỉ xuất hiện ở mục #1 còn `"chuyên khoa"` nằm ở mục #6, trọng số IDF của các từ thừa kéo điểm khớp xuống dưới ngưỡng `KB_MIN_SCORE=0.2` dẫn tới `found=false`. Khi hỏi thẳng *"Phòng khám có những chuyên khoa nào?"* (ở phiên `cp4-cfg3`), bot trả lời đủ cả 6 chuyên khoa. **Cách sửa đề xuất:** bổ sung hướng dẫn trong mô tả tool `search_knowledge` không thêm tên phòng khám vào `query`, hoặc nâng cấp tìm kiếm ngữ nghĩa bằng embedding (Bài nâng cao A).
2. **Độ trễ dài / ngắt dở trên câu trần thuật ngắn (#5 — lỗi Turn-taking):** Câu *"Muốn hủy hoặc đổi lịch hẹn khám"* không có từ nghi vấn ở cuối nên `LocalSmartTurnAnalyzerV3` (tối ưu chủ yếu cho tiếng Anh) đôi khi phân loại là `EndOfTurnState.INCOMPLETE` và chờ thêm tới ngưỡng tối đa 3 giây. **Cách xử lý:** đã chốt `VAD_STOP_SECS=0.8` và ánh xạ trực tiếp sang `GeminiVADParams(silence_duration_ms=800)` giúp phản hồi ổn định hơn; có thể cân nhắc tắt SmartTurn tiếng Anh khi chạy thuần tiếng Việt.
3. **Lỗi đọc số tổng đài & nhận dạng từ viết tắt (#4, #8 — lỗi TTS & STT):** Ở #4, TTS đọc `1900 6886` thành *"mười chín trăm sáu tám tám sáu"*; ở #8, STT ghi `BHYT` thành `BHIT` (may mắn vẫn khớp nhờ cụm `"bảo hiểm y tế"` đứng trước). **Cách sửa ở dữ liệu:** viết tách rõ cách đọc tổng đài trong `knowledge/faq.md` (ví dụ *"một chín không không, sáu tám tám sáu"*) để giọng nói tự nhiên hơn.

## 5. Kết quả bài nâng cao (C & E — Trước / Sau)

### Bài nâng cao C — Đo latency tự động (`TurnLatencyObserver` + `voice-agent latency`)
- **Code & test mới:** `src/voice_agent/latency.py`, gắn observer vào `src/voice_agent/bot.py`, bổ sung `TranscriptLogger.write_latency` trong `src/voice_agent/transcript.py`, thêm lệnh `voice-agent latency` trong `src/voice_agent/cli.py`, cùng 5 unit test trong `tests/test_latency.py`.
- **So sánh Trước / Sau trên dữ liệu đo thật:**

| Phương pháp đo | Số lượt đo | Latency TB (s) | p90 (s) | Nhận xét |
| --- | ---: | ---: | ---: | --- |
| Trước (chỉ đọc dòng `GeminiLiveLLMService TTFB` rời rạc trên terminal) | Thủ công từng dòng | ~4.69 *(ước lượng TTFB LLM riêng lẻ, thiếu chặng output audio)* | Không tự tính được | Không lưu ra JSONL, bỏ sót độ trễ từ lúc dừng nói đến khi âm thanh phát ra (`+0.13s` đến `+0.16s`, vd câu #22: TTFB 4.084s vs thực tế 4.219s; câu #18: TTFB 11.334s vs thực tế 11.485s) |
| Sau (`TurnLatencyObserver` + `voice-agent latency`) | 27 lượt (9 phiên; riêng `cp4-cfg3`: 6 lượt) | **7.77s** *(riêng `cp4-cfg3`: **4.85s**)* | **12.71s** *(riêng `cp4-cfg3`: **6.07s**)* | Tự động ghi chuẩn từng lượt vào JSONL, bỏ qua câu chào và frame lặp, tổng hợp ngay `mean / p50 / p90 / min / max` bằng 1 lệnh |

### Bài nâng cao E — Speech-to-Speech (`GeminiLiveLLMService`)
- **Code & test mới:** Bổ sung provider `gemini_live` và `GEMINI_API_KEY` trong `src/voice_agent/config.py`, `src/voice_agent/services.py`, `src/voice_agent/bot.py`, `src/voice_agent/cli.py`, cùng 3 unit test trong `tests/test_gemini_live.py` và bảo vệ chống lộ key Gemini trong `tests/test_release_safety.py`.
- **So sánh giữa các cấu hình Speech-to-Speech đo thực tế (cùng 6 câu CP4):**
  - `models/gemini-3.8-live` (baseline `max_tokens=300`, `VAD=0.2s`): `mean = 10.94s`, `p90 = 12.63s`, 2/6 hoàn chỉnh.
  - `models/gemini-3.1-flash-live-preview` (`max_tokens=1024`, `VAD=0.8s`): `mean = 12.03s`, `p90 = 15.38s`, 5/6 hoàn chỉnh.
  - `models/gemini-4-live` (`max_tokens=1024`, `VAD=0.8s`, cấu hình chốt): **`mean = 4.85s`**, **`p90 = 6.07s`**, **6/6 hoàn chỉnh**, giữ nguyên function calling `search_knowledge` và chỉ cần duy nhất 1 `GEMINI_API_KEY`.
