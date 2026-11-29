import asyncio
import os
import edge_tts

# Có thể đổi sang "vi-VN-HoaiMyNeural" (giọng Nữ) nếu muốn
VOICE = "vi-VN-NamMinhNeural"
RATE = "+5%"
OUT_DIR = "voiceover_sprint4"

SCENES = {
    "01_canh1_gioithieu.mp3": (
        "Chùa Cầu chỉ an toàn khi không quá 20 người cùng lúc trên cầu. "
        "Nhóm 50 xây dựng Smart Cầu A I, gồm camera A I đếm người, cảnh báo quá tải và thống kê khách tự động. "
        "Đây là bản demo M V P của Sprint 4."
    ),
    "02_canh3_succhua.mp3": (
        "Quản trị viên đăng nhập và đặt tạm sức chứa 4 người để dễ trình diễn, "
        "ngưỡng Vàng tự tính là 3. Mọi thay đổi cấu hình đều được ghi nhật ký."
    ),
    "03_canh4_demkhach.mp3": (
        "Do chưa lắp camera tại di tích, nhóm đưa video ghi tại cửa Chùa Cầu vào chính chương trình camera "
        "thay cho camera trực tiếp. Mỗi khách được theo dõi bằng một mã. Khi điểm chân bước qua vạch vào phía cầu, "
        "hệ thống cộng một lượt vào và gửi ngay về máy chủ, trang quản lý cập nhật trong vòng 2 giây."
    ),
    "04_canh5_canhbao_vang.mp3": (
        "Để tạo tình huống quá tải, nhóm gửi lượt qua cầu bằng công cụ giả lập, đúng định dạng dữ liệu camera gửi. "
        "Đủ 3 người, tức 75 phần trăm sức chứa, hệ thống chuyển Vàng. "
        "Bảng đèn LED nhắc khách và người trực nhận tin Telegram kèm tình hình hiện tại."
    ),
    "05_canh6_canhbao_do.mp3": (
        "Cầu vượt sức chứa. Sau 15 giây liên tục hệ thống mới chuyển Đỏ để tránh báo nhầm. "
        "Bảng đèn LED báo tạm dừng lên cầu, Telegram gửi tin Đỏ có nút Đã xử lý, "
        "trang Trực ca mở một sự cố mới."
    ),
    "06_canh7_xacnhan.mp3": (
        "Người trực xác nhận chỉ bằng một chạm, cả nhóm trực biết ai đang xử lý."
    ),
    "07_canh7_tudong.mp3": (
        "Khi số người về mức an toàn đủ 15 giây, sự cố tự đóng và hệ thống gửi tóm tắt."
    ),
    "08_canh10_baocao_pdf.mp3": (
        "Dữ liệu được lưu vào cơ sở dữ liệu và đọc lại thành báo cáo P D F theo thể thức văn bản hành chính, "
        "gồm tổng lượt vào và sự cố trong ngày."
    ),
    "09_canh11_ngoaile.mp3": (
        "Đăng nhập sai mật khẩu bị từ chối. Camera mất tín hiệu được báo ngay. "
        "Người trực không truy cập được chức năng quản trị. Cảm ơn thầy đã theo dõi."
    ),
}

async def generate_one(filename: str, text: str):
    path = os.path.join(OUT_DIR, filename)
    # Bỏ qua nếu file đã tạo thành công trước đó (> 1 KB)
    if os.path.exists(path) and os.path.getsize(path) > 1024:
        print(f"Đã có sẵn, bỏ qua: {path}")
        return

    for attempt in range(1, 4):
        try:
            communicate = edge_tts.Communicate(text, VOICE, rate=RATE)
            await communicate.save(path)
            if os.path.exists(path) and os.path.getsize(path) > 1024:
                print(f"Đã tạo: {path}")
                return
        except Exception as e:
            if os.path.exists(path) and os.path.getsize(path) == 0:
                os.remove(path)
            print(f"Lỗi lần {attempt} ở {filename}: {e}")
            await asyncio.sleep(3 * attempt)

    print(f"THẤT BẠI sau 3 lần thử: {filename}")

async def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for filename, text in SCENES.items():
        await generate_one(filename, text)
        await asyncio.sleep(2)  # Nghỉ 2 giây tránh bị giới hạn tốc độ

if __name__ == "__main__":
    asyncio.run(main())