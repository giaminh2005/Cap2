"""
tools/sua_opencv.py  —  Sua loi "OpenCV khong mo duoc cua so camera" bang 1 lenh.

Nguyen nhan: pip install deepface / ultralytics hay cai KEM goi
`opencv-contrib-python-headless` (OpenCV 5, KHONG co giao dien). Goi nay ten khac
`opencv-python` nen ghim phien ban trong requirements.txt khong chan duoc; no de len
cv2 va cua so camera khong mo duoc.

CHAY (trong .venv, sau MOI lan pip install):
    python tools/sua_opencv.py            # kiem tra, hong thi tu sua
    python tools/sua_opencv.py --check    # chi kiem tra, khong sua
"""

import argparse
import subprocess
import sys

PACKAGES = ["opencv-python", "opencv-python-headless", "opencv-contrib-python", "opencv-contrib-python-headless"]
GOOD_SPEC = "opencv-python>=4.9,<5"


def _pip(*args):
    return subprocess.run([sys.executable, "-m", "pip", *args], capture_output=True, text=True)


def installed():
    """Tra ve {ten_goi: phien_ban} cac goi OpenCV dang cai."""
    found = {}
    for p in PACKAGES:
        r = _pip("show", p)
        if r.returncode == 0:
            ver = next((ln.split(":", 1)[1].strip() for ln in r.stdout.splitlines() if ln.startswith("Version:")), "?")
            found[p] = ver
    return found


def window_ok():
    """Chay rieng 1 tien trinh Python moi (cv2 da nap thi khong nap lai duoc) de thu mo cua so."""
    code = ("import cv2,sys; v=cv2.__version__; cv2.namedWindow('t'); cv2.destroyAllWindows(); "
            "sys.exit(0 if int(v.split('.')[0]) < 5 else 3)")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    return r.returncode == 0


def is_healthy(found):
    return (list(found) == ["opencv-python"] and found["opencv-python"].split(".")[0] == "4" and window_ok())


def fix():
    for attempt in range(3):                      # go nhieu lan: moi lan pip chi go 1 ban neu bi cai chong
        left = installed()
        if not left:
            break
        print(f"  Go: {', '.join(f'{k} {v}' for k, v in left.items())}")
        _pip("uninstall", "-y", *left)
    print(f"  Cai: {GOOD_SPEC}")
    r = _pip("install", "--force-reinstall", "--no-deps", GOOD_SPEC)
    if r.returncode != 0:
        print(r.stdout[-800:], r.stderr[-800:])
        return False
    return True


def main():
    ap = argparse.ArgumentParser(description="Kiem tra / sua OpenCV cho cua so camera")
    ap.add_argument("--check", action="store_true", help="Chi kiem tra, khong sua")
    args = ap.parse_args()

    found = installed()
    print("OpenCV dang cai:", ", ".join(f"{k} {v}" for k, v in found.items()) or "(chua co)")
    if found and is_healthy(found):
        print("OK: OpenCV 4 co giao dien, cua so camera mo duoc. Khong can sua.")
        return 0
    if args.check:
        print("LOI: OpenCV hien tai khong mo duoc cua so camera. Chay:  python tools/sua_opencv.py")
        return 1
    print("Dang sua...")
    if not fix():
        print("Sua KHONG thanh cong. Gui toan bo noi dung tren cho nhom.")
        return 1
    found = installed()
    if is_healthy(found):
        print(f"DA SUA XONG: {', '.join(f'{k} {v}' for k, v in found.items())}. Chay lai camera duoc roi.")
        return 0
    print("Van chua on. Dong het cua so Python/VS Code dang dung .venv roi chay lai lenh nay.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
