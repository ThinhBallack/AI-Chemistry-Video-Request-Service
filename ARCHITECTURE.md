# Architecture Note: Growtrics Video Service

This document describes the core architectural aspects of the AI Video Generation application, from the background processing lifecycle, storage management, and cost optimization to how the nondeterminism of AI APIs is handled.

## 1. Job Lifecycle
The process of generating video using AI is usually time-consuming (from tens of seconds to a few minutes). Therefore, the API is designed using the **Asynchronous Background Task** model.
- **PENDING**: As soon as a user sends a `POST /jobs` request with a query, the system creates a record in the database with the `PENDING` status and immediately returns a `job_id` so the user does not experience timeouts. The actual task is pushed to FastAPI's BackgroundTasks.
- **PROCESSING**: When the Background Task starts running, the status is updated to `PROCESSING`. The system sequentially calls APIs to generate Text (Script), Audio (Voice), and Image, and then uses FFmpeg to stitch them together.
- **COMPLETED**: If all steps are successful and FFmpeg finishes rendering the mp4, the status changes to `COMPLETED`, and the physical path of the video file is saved to the database.
- **FAILED**: If any step encounters an unrecoverable error (after retrying), the status will be `FAILED` along with a detailed `error_message`.

## 2. Storage Boundaries
- **Metadata & State**: Stored in a PostgreSQL database (running in Docker). The `video_jobs` table stores all queries, statuses, creation times, and video paths.
- **Physical Media (Artifacts)**: Because video/audio files are typically large, the system does not store binaries in the Database. Instead, all generated files (mp3, png, mp4) are stored in the `/app/artifacts` directory within the container, which is directly bind-mounted to the `./artifacts` directory on the Host machine.
  - This ensures the MP4 file remains safely on the host machine even if the API container is deleted.
  - Temporary files (mp3, png) will be automatically deleted in the `finally` block of the code to save space, keeping only the final `mp4` output.

## 3. Cost Management & Providers
The system allows flexible configuration (via the `AI_PROVIDER` variable in `.env`) to optimize budgets:
- **`openai` (Default - Paid)**:
  - Text Generation: `gpt-4o-mini`
  - Audio Generation: `tts-1`
  - Image Generation: `dall-e-3`
  - *Evaluation*: Excellent image and voice quality, but incurs a cost for each request.
- **`gemini` (Completely Free)**:
  - Text Generation: `gemini-3.1-pro-preview` (Free via Google AI Studio)
  - Audio Generation: `gTTS` (Uses Google Translate's free tool)
  - Image Generation: `pollinations.ai` API (Free, no key required)
  - *Evaluation*: Slightly higher failure rate, basic voice quality (Robotic), but saves 100% of the budget during the development and testing phases.

## 4. Taming AI Nondeterminism
Generative AI models do not operate like standard deterministic code (1+1=2). Sometimes APIs are rate-limited, time out, or produce garbage output. The system applies a "3-Layer Armor" to self-recover:
1. **Retries (Automatic Retry)**:
   - Uses the `tenacity` library to wrap (decorator) all API calls.
   - Strategy: Exponential Backoff (wait time increases exponentially after each error) and a maximum of `stop_after_attempt(2)` to prevent spamming the server.
2. **Validation Guardrails**:
   - *Text*: If the LLM returns a script that is too short (< 10 characters) or empty, the system will raise a `ValueError` to trigger a Retry to generate a new script.
   - *Media*: After generating MP3/PNG, the code verifies using `os.path.exists` and `os.path.getsize > 0`. This prevents corrupted (0 byte) files from being passed to FFmpeg.
3. **Smart Fallback (Cross-Redundancy)**:
   - The code catches errors using `try...except` at the Job Pipeline layer.
   - If `AI_PROVIDER=gemini` encounters a severe network error that cannot be resolved, the system automatically jumps to use OpenAI (if a key is available) to complete the job instead of reporting FAILED to the User, ensuring the video generation experience is not interrupted.

---

# Architecture Note: Growtrics Video Service

Tài liệu này mô tả các khía cạnh kiến trúc cốt lõi của ứng dụng AI Video Generation, từ vòng đời xử lý background, quản lý lưu trữ, tối ưu chi phí đến cách xử lý tính bất định của các API AI.

## 1. Vòng đời xử lý Job (Job Lifecycle)
Quá trình sinh video sử dụng AI thường tốn nhiều thời gian (hàng chục giây đến vài phút). Do đó, API được thiết kế theo mô hình **Asynchronous Background Task**.
- **PENDING**: Ngay khi user gửi request `POST /jobs` với query, hệ thống tạo một record trong CSDL với trạng thái `PENDING` và trả về `job_id` lập tức để user không bị timeout. Task thực sự được đẩy vào BackgroundTasks của FastAPI.
- **PROCESSING**: Khi Background Task bắt đầu chạy, trạng thái được cập nhật thành `PROCESSING`. Hệ thống lần lượt gọi API sinh Text (Script), Audio (Voice) và Image, sau đó dùng FFmpeg ghép lại.
- **COMPLETED**: Nếu tất cả các bước thành công và FFmpeg render xong mp4, trạng thái chuyển thành `COMPLETED`, lưu đường dẫn vật lý của file video vào database.
- **FAILED**: Bất kỳ bước nào gặp lỗi không thể phục hồi (sau khi đã thử lại), trạng thái sẽ là `FAILED` kèm theo `error_message` chi tiết.

## 2. Ranh giới lưu trữ (Storage Boundaries)
- **Metadata & Trạng thái**: Được lưu trong cơ sở dữ liệu PostgreSQL (chạy trong Docker). Bảng `video_jobs` lưu trữ toàn bộ các query, trạng thái, thời gian tạo, và đường dẫn video.
- **Media Vật lý (Physical Artifacts)**: Do video/audio thường có dung lượng lớn, hệ thống không lưu nhị phân (binary) vào Database. Thay vào đó, tất cả file sinh ra (mp3, png, mp4) được lưu trữ tại thư mục `/app/artifacts` trong container, thư mục này được map (bind mount) trực tiếp với thư mục `./artifacts` ở máy Host.
  - Điều này giúp file MP4 vẫn tồn tại an toàn ở máy gốc ngay cả khi container API bị xóa.
  - Các file tạm (mp3, png) sẽ được tự động xoá trong block `finally` của code để tiết kiệm dung lượng, chỉ giữ lại thành phẩm `mp4`.

## 3. Quản lý Chi phí & Nhà cung cấp (Cost & Providers)
Hệ thống cho phép cấu hình linh hoạt (qua biến `AI_PROVIDER` trong `.env`) để tối ưu ngân sách:
- **`openai` (Mặc định - Trả phí)**:
  - Sinh Text: `gpt-4o-mini`
  - Sinh Audio: `tts-1`
  - Sinh Image: `dall-e-3`
  - *Đánh giá*: Chất lượng hình ảnh và giọng đọc cực tốt, nhưng tốn phí cho mỗi request.
- **`gemini` (Hoàn toàn Miễn phí)**:
  - Sinh Text: `gemini-3.1-pro-preview` (Miễn phí qua Google AI Studio)
  - Sinh Audio: `gTTS` (Dùng tool miễn phí của Google Translate)
  - Sinh Image: API `pollinations.ai` (Miễn phí, không cần key)
  - *Đánh giá*: Tỷ lệ fail cao hơn một chút, chất lượng giọng đọc cơ bản (Robot), nhưng tiết kiệm 100% ngân sách ở giai đoạn phát triển và test.

## 4. Kiểm soát sự bất định của AI (Taming Nondeterminism)
Các mô hình AI sinh tạo không hoạt động giống code thông thường (1+1=2). Đôi khi API bị rate limit, timeout, hoặc sinh ra kết quả sai lệch. Hệ thống áp dụng "Áo giáp 3 lớp" để tự phục hồi:
1. **Retries (Thử lại tự động)**:
   - Sử dụng thư viện `tenacity` bọc (decorator) tất cả các API calls.
   - Chiến lược: Exponential Backoff (chờ đợi thời gian tăng dần sau mỗi lần lỗi) và tối đa `stop_after_attempt(2)` để chống dội bom server.
2. **Validation Guardrails (Kiểm duyệt)**:
   - *Text*: Nếu LLM trả về script quá ngắn (< 10 ký tự) hoặc rỗng, hệ thống sẽ ném lỗi `ValueError` để kích hoạt Retry sinh lại kịch bản mới.
   - *Media*: Sau khi sinh MP3/PNG, code kiểm tra bằng `os.path.exists` và `os.path.getsize > 0`. Tránh tình trạng file lỗi (0 byte) được chuyển cho FFmpeg.
3. **Smart Fallback (Dự phòng chéo)**:
   - Code bắt lỗi bằng `try...except` ở tầng Job Pipeline.
   - Nếu `AI_PROVIDER=gemini` gặp lỗi mạng nghiêm trọng không thể khắc phục, hệ thống tự động nhảy sang dùng OpenAI (nếu có key) để hoàn tất job thay vì báo FAILED cho User, giúp trải nghiệm sinh video không bị gián đoạn.
