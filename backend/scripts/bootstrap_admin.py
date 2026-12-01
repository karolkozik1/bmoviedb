import argparse

from sqlalchemy import select, text

from app.core.roles import UserRole
from app.db.session import SessionLocal
from app.models.user import User

def bootstrap_admin(email: str) -> None:
    with SessionLocal() as db:
        try:
            db.execute(text("SELECT pg_advisory_xact_lock(420001)"))
            existing_admin = db.scalar(select(User).where(User.role == UserRole.ADMIN.value))
            
            if existing_admin is not None:
                print("An administrator already exists.")
                print("Use the admin API to manage roles.")
                return
        
            user = db.scalar(select(User).where(User.email == email))
            
            if user is None:
                print("User not found. Register first.")
                return
            
            if not user.is_active:
                print("Cannot promote an inactive user.")
                return
            
            user.role = UserRole.ADMIN.value
            
            db.commit()
            
            print(f"Administrator created: " f"{user.username} ({user.email})")
            
        except Exception:
            db.rollback()
            raise
        
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    
    parser.add_argument( "--email", required=True, help="Email of the registered user")
    parser.add_argument("--confirm", action="store_true", help="Confirm administrator bootstrap")
    
    args = parser.parse_args()
    if not args.confirm:
        parser.error("Administrator boostrap requires --confirm")
    bootstrap_admin(args.email)
    
