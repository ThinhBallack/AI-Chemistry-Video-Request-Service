# Growtrics AI Video Service

This system provides an API for automatically generating chemistry educational videos using AI. The service uses an Asynchronous Tasks model so users don't have to wait for the long video rendering process.

The system allows configuration to use paid AI (OpenAI) for the best quality, or completely free AI (Gemini + gTTS + Pollinations) for development environments.

## 1. Prerequisites
- [Docker](https://docs.docker.com/get-docker/) & Docker Compose
- API Keys (OpenAI or Google Gemini)

## 2. Setup

1. Copy the environment file:
   ```bash
   cp .env.example .env
   ```

2. Open the `.env` file and fill in the configuration:
   ```env
   # If you want to use OpenAI (high quality, paid)
   OPENAI_API_KEY=sk-...
   AI_PROVIDER=openai
   
   # If you want to use the completely free method
   GEMINI_API_KEY=AIzaSy...
   GEMINI_MODEL=gemini-3.1-pro-preview
   AI_PROVIDER=gemini
   
   DATABASE_URL=postgresql://growtrics:securepassword@db:5432/videodb
   ```

## 3. Running with Docker

Use Docker Compose to launch both the API Server and PostgreSQL Database:

```bash
# Build and run containers in the background
docker compose up -d --build

# View system logs
docker compose logs -f api
```

The API will be available at: **http://localhost:8000**
Swagger Documentation (Interactive API Docs): **http://localhost:8000/docs**

## 4. API Testing Guide

You can use tools like Postman, cURL, or test directly at `http://localhost:8000/docs`.

### Step 1: Request a new Video generation
Send a request with the topic to be explained (e.g., Gravity, Periodic Table...).

```bash
curl -X 'POST' \
  'http://localhost:8000/jobs' \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -d '{
  "query": "Explain covalent bonds in chemistry"
}'
```
**Immediate Response**: You will receive a `job_id` and a `PENDING` status. The video is being generated in the background by a Background Task.

### Step 2: Check Job status
Use the received `job_id` to see if the video has finished rendering.

```bash
curl -X 'GET' 'http://localhost:8000/jobs/{job_id}'
```
The status will change from `PENDING` -> `PROCESSING` -> `COMPLETED`. (If an error occurs, the status will be `FAILED`).

### Step 3: Download/View the final Video
When the status is `COMPLETED`, call the following API to download the mp4 video to your machine.

```bash
curl -X 'GET' 'http://localhost:8000/jobs/{job_id}/video' --output chemistry_video.mp4
```

> **Note**: The original video is also saved directly in the `./artifacts` folder on your hard drive via Docker's Bind Mount mechanism.

## Architecture Reference
Please read the [ARCHITECTURE.md](ARCHITECTURE.md) file to understand more about the design, processing lifecycle, storage structure, and the reliability mechanisms (Retry/Fallback/Validation) of the AI Generators.

---

# Growtrics AI Video Service

Hệ thống cung cấp API tạo video giải thích kiến thức hóa học tự động bằng AI. Service này sử dụng mô hình Asynchronous Tasks để người dùng không phải chờ đợi quá trình render video kéo dài.

Hệ thống cho phép cấu hình sử dụng AI có phí (OpenAI) với chất lượng tốt nhất, hoặc AI hoàn toàn miễn phí (Gemini + gTTS + Pollinations) dùng cho môi trường phát triển.

## 1. Yêu cầu hệ thống (Prerequisites)
- [Docker](https://docs.docker.com/get-docker/) & Docker Compose
- API Keys (OpenAI hoặc Google Gemini)

## 2. Cài đặt & Cấu hình (Setup)

1. Sao chép file môi trường:
   ```bash
   cp .env.example .env
   ```

2. Mở file `.env` và điền cấu hình:
   ```env
   # Nếu muốn dùng OpenAI (chất lượng cao, trả phí)
   OPENAI_API_KEY=sk-...
   AI_PROVIDER=openai
   
   # Nếu muốn dùng phương án hoàn toàn miễn phí
   GEMINI_API_KEY=AIzaSy...
   GEMINI_MODEL=gemini-3.1-pro-preview
   AI_PROVIDER=gemini
   
   DATABASE_URL=postgresql://growtrics:securepassword@db:5432/videodb
   ```

## 3. Chạy ứng dụng (Running with Docker)

Sử dụng Docker Compose để khởi chạy cả API Server và PostgreSQL Database:

```bash
# Build và chạy container ngầm
docker compose up -d --build

# Xem log hệ thống
docker compose logs -f api
```

API sẽ có sẵn tại: **http://localhost:8000**
Tài liệu Swagger (Interactive API Docs): **http://localhost:8000/docs**

## 4. Hướng dẫn Test API

Bạn có thể dùng công cụ như Postman, cURL hoặc trực tiếp tại `http://localhost:8000/docs`.

### Bước 1: Yêu cầu sinh Video mới
Gửi request với chủ đề cần giải thích (VD: Trọng lực, Bảng tuần hoàn...).

```bash
curl -X 'POST' \
  'http://localhost:8000/jobs' \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -d '{
  "query": "Giải thích về liên kết cộng hoá trị trong hoá học"
}'
```
**Phản hồi (Immediate Response)**: Bạn sẽ nhận được `job_id` và trạng thái `PENDING`. Video đang được tạo ngầm trong Background Task.

### Bước 2: Kiểm tra trạng thái Job
Sử dụng `job_id` nhận được để xem video đã render xong chưa.

```bash
curl -X 'GET' 'http://localhost:8000/jobs/{job_id}'
```
Trạng thái sẽ thay đổi từ `PENDING` -> `PROCESSING` -> `COMPLETED`. (Nếu xảy ra lỗi, trạng thái sẽ là `FAILED`).

### Bước 3: Tải/Xem Video thành phẩm
Khi trạng thái là `COMPLETED`, gọi API sau để tải video mp4 về máy.

```bash
curl -X 'GET' 'http://localhost:8000/jobs/{job_id}/video' --output chemistry_video.mp4
```

> **Lưu ý**: Video gốc cũng được lưu ngay tại thư mục `./artifacts` ở ổ cứng máy bạn thông qua cơ chế Bind Mount của Docker.

## Tham khảo Kiến trúc
Vui lòng đọc file [ARCHITECTURE.md](ARCHITECTURE.md) để hiểu sâu hơn về thiết kế, vòng đời xử lý, cấu trúc lưu trữ và các cơ chế xử lý độ ổn định (Retry/Fallback/Validation) của các AI Generator.
