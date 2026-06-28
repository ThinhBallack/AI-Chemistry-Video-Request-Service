# Sử dụng image Python gọn nhẹ
FROM python:3.11

# Thiết lập thư mục làm việc trong container
WORKDIR /app

# Cài đặt ffmpeg cho xử lý video
RUN apt-get update && apt-get install -y ffmpeg

# Copy requirements và cài đặt
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy toàn bộ mã nguồn vào container
COPY . .

# Lệnh chạy FastAPI server
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]