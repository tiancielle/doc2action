from sqlalchemy.orm import Session
from app.database import SessionLocal, Base, engine
from app.models import User, Module, UserRole, ResourceStatus, DocumentType
from app.auth import get_password_hash
import os


def seed_database():
    """Seed the database with demo users and initial modules."""
    db = SessionLocal()
    
    try:
        # Check if users already exist
        existing_users = db.query(User).count()
        if existing_users > 0:
            print("Database already seeded. Skipping...")
            return
        
        # Create demo users
        demo_users = [
            User(
                full_name="Marie Dupont",
                email="etudiant@demo.com",
                hashed_password=get_password_hash("demo123"),
                role=UserRole.STUDENT,
                is_active=True
            ),
            User(
                full_name="Prof. Jean Martin",
                email="professeur@demo.com",
                hashed_password=get_password_hash("demo123"),
                role=UserRole.PROFESSOR,
                is_active=True
            ),
            User(
                full_name="Admin Système",
                email="admin@demo.com",
                hashed_password=get_password_hash("demo123"),
                role=UserRole.ADMIN,
                is_active=True
            ),
        ]
        
        for user in demo_users:
            db.add(user)
        
        db.commit()
        print(f"Created {len(demo_users)} demo users")
        
        # Create initial modules
        modules = [
            Module(name="Machine Learning", code="ML101", description="Introduction au machine learning"),
            Module(name="Deep Learning", code="DL201", description="Réseaux de neurones profonds"),
            Module(name="Computer Vision", code="CV301", description="Traitement d'images et vision par ordinateur"),
            Module(name="Natural Language Processing", code="NLP401", description="Traitement du langage naturel"),
            Module(name="Big Data", code="BD501", description="Traitement de données massives"),
            Module(name="Generative AI", code="GAI601", description="IA générative et LLMs"),
        ]
        
        for module in modules:
            db.add(module)
        
        db.commit()
        print(f"Created {len(modules)} modules")
        
        print("Database seeded successfully!")
        
    except Exception as e:
        db.rollback()
        print(f"Error seeding database: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    # Create tables
    Base.metadata.create_all(bind=engine)
    seed_database()
