from app import create_app
app = create_app({'TESTING': True, 'SKIP_SEED': False})
with app.app_context():
    from models import Record, db
    records = Record.query.limit(10).all()
    for r in records:
        print(r.id, r.demo_id, r.image_filename, r.quality_status)
