import os
from app import create_app
from services.audit import verify_audit_chain
from models import db, User, Record, AuditEntry

def main():
    # Create app with testing config
    app = create_app({
        'TESTING': True,
        'WTF_CSRF_ENABLED': False,  # disable CSRF for test client convenience
        'SKIP_SEED': False,
    })
    with app.app_context():
        # Ensure DB is set up and seeded
        db.create_all()
        # Verify audit chain integrity initially
        print('Initial audit chain intact:', verify_audit_chain())
        # Login as operator and perform a scan (simulate upload)
        client = app.test_client()
        # Get login page to fetch session cookie
        client.get('/login')
        # Login operator
        resp = client.post('/login', data={'username': 'operator', 'password': 'Operator@123'}, follow_redirects=True)
        print('Login operator status:', resp.status_code)
        # Perform a scan with a good synthetic image (record 1)
        # Use an existing seeded image path
        record = Record.query.filter_by(quality_status='Good').first()
        if record:
            image_path = os.path.join(app.instance_path, record.image_filename)
            with open(image_path, 'rb') as f:
                data = {
                    'demo_id': record.demo_id,
                    'kit_type': record.kit_type,
                    'image': (f, os.path.basename(image_path))
                }
                # Upload to /scan (assuming route exists)
                upload_resp = client.post('/scan', data=data, content_type='multipart/form-data', follow_redirects=True)
                print('Upload response code:', upload_resp.status_code)
        # Verify audit chain after operations
        print('Post-operations audit chain intact:', verify_audit_chain())
        # Attempt to tamper audit entry directly in DB
        entry = AuditEntry.query.first()
        if entry:
            entry.details = {'tampered': True}
            try:
                db.session.commit()
            except Exception as e:
                print('Commit error (expected):', e)
        # Verify chain broken
        print('After tamper audit chain intact:', verify_audit_chain())

if __name__ == '__main__':
    main()
