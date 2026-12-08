from flask import Flask
from database_config import DevelopmentConfig
from models import db

app = Flask(__name__)
app.config.from_object(DevelopmentConfig)
db.init_app(app)

with app.app_context():
    print("Creating database tables...")
    db.create_all()
    print("✓ Database tables created successfully!")