import getpass
import sys

from sqlalchemy import select

from app.database import Base, SessionLocal, engine, ensure_database
from app.models import User
from app.security import hash_password


def main() -> int:
    ensure_database()
    Base.metadata.create_all(bind=engine)

    username = input("Tên đăng nhập quản trị: ").strip().lower()
    display_name = input("Tên hiển thị: ").strip()
    password = getpass.getpass("Mật khẩu (tối thiểu 8 ký tự): ")

    if len(username) < 3 or not display_name or len(password) < 8:
        print("Thông tin không hợp lệ: tên đăng nhập tối thiểu 3 ký tự, mật khẩu tối thiểu 8 ký tự.")
        return 1

    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.username == username)) is not None:
            print("Tên đăng nhập này đã tồn tại.")
            return 1
        db.add(
            User(
                username=username,
                display_name=display_name,
                password_hash=hash_password(password),
                is_admin=True,
            )
        )
        db.commit()

    print(f"Đã tạo quản trị viên: {username}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
