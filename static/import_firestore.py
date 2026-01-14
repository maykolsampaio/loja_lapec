import json
from datetime import datetime
import firebase_admin
from firebase_admin import credentials, firestore

SERVICE_ACCOUNT_PATH = "service-account.json"
SEED_PATH = "lapec_firestore_uma_col.json"
PROJECT_ID = None  # opcional


def parse_ts(iso_str):
    # Converte "2026-01-08T12:34:56Z" em datetime
    if iso_str.endswith('Z'):
        iso_str = iso_str.replace('Z', '+00:00')
    return datetime.fromisoformat(iso_str)


def init_db():
    if not firebase_admin._apps:
        cred = credentials.Certificate(SERVICE_ACCOUNT_PATH)
        firebase_admin.initialize_app(cred, {"projectId": PROJECT_ID} if PROJECT_ID else None)
    return firestore.client()


def set_doc_with_ts(ref, data):
    # Converte createdAt/updatedAt (ISO) para Firestore Timestamp
    data = dict(data)
    for k in ("createdAt", "updatedAt"):
        v = data.get(k)
        if isinstance(v, str):
            data[k] = firestore.SERVER_TIMESTAMP if k == "updatedAt" else parse_ts(v)
    ref.set(data)


def write_products_with_variants(db, products):
    for p in products:
        pid = p.get("id")
        data = {k: v for k, v in p.items() if k not in ("id", "subcollections")}
        pref = db.collection("products").document(pid)
        set_doc_with_ts(pref, data)
        
        # subcoleções (variants)
        subs = p.get("subcollections", {})
        variants = subs.get("variants", [])
        if variants:
            vbatch = db.batch()
            vcol = pref.collection("variants")
            for v in variants:
                vid = v.get("id")
                vdata = {k: vv for k, vv in v.items() if k != "id"}
                vref = vcol.document(vid)
                vbatch.set(vref, vdata)
            vbatch.commit()
            print(f"    [OK] {len(variants)} variantes em products/{pid}/variants")


def main():
    with open(SEED_PATH, 'r', encoding='utf-8') as f:
        payload = json.load(f)
        
    db = init_db()

    # Apenas a coleção products (que agora contém categorias, inventory e media embutidos)
    write_products_with_variants(db, payload.get("products", []))

    print("[FINALIZADO] Importação completa para Firestore (Coleção única: products).")

if __name__ == "__main__":
    main()

