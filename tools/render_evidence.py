"""Render the saved evidence/*.txt outputs as terminal-style PNG images and draw the ER diagram.
These images are RENDERED FROM the real output files produced by the scripts (they are not live
screen captures). Re-run any script, then re-run this file to refresh the images.
Usage: python tools/render_evidence.py
"""
import pathlib, datetime
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
FONT = "C:/Windows/Fonts/consola.ttf"; FONTB = "C:/Windows/Fonts/consolab.ttf"
SANS = "C:/Windows/Fonts/segoeui.ttf"; SANSB = "C:/Windows/Fonts/segoeuib.ttf"

JOBS = [  # (evidence txt, png name, window title / command shown)
 ("portfolio-1-database-design/evidence/constraint_tests.txt", "P1_constraint_tests.png", "python build_db.py"),
 ("portfolio-2-query-optimisation/evidence/execution_plans_and_timings.txt", "P2_execution_plans_and_timings.png", "python benchmark.py"),
 ("portfolio-3-transactions-concurrency/evidence/transaction_output.txt", "P3_sqlite_transactions.png", "python transactions_demo.py"),
 ("portfolio-3-transactions-concurrency/evidence/postgres_real_output.txt", "P3_postgresql_isolation.png", "python postgres_isolation_demo.py   (PostgreSQL 16 in Docker)"),
 ("portfolio-3-transactions-concurrency/evidence/postgres_write_skew_output.txt", "P3_write_skew.png", "python postgres_write_skew_demo.py   (PostgreSQL 16)"),
 ("portfolio-5-distributed-cloud/evidence/sharded_cluster_real_output.txt", "P5_sharded_cluster.png", "docker compose -f docker-compose.sharded.yml up -d ; mongosh sharded_demo.js"),
 ("portfolio-4-nosql/evidence/mongo_output.txt", "P4_mongo_demo_real_server.png", "python mongo_demo.py   (MongoDB 7, Docker)"),
 ("portfolio-4-nosql/evidence/mongosh_real_output.txt", "P4_mongosh_transaction.png", "mongosh mongosh_script.js   (3-node replica set)"),
 ("portfolio-5-distributed-cloud/evidence/sim_output.txt", "P5_shard_replica_simulation.png", "python shard_replica_sim.py"),
 ("portfolio-5-distributed-cloud/evidence/replicaset_real_output.txt", "P5_replicaset_failover.png", "docker compose up -d ; rs.initiate ; docker stop <primary>"),
]

def terminal(txt_path, png_path, title):
    lines = pathlib.Path(txt_path).read_text(encoding="utf-8", errors="replace").replace("\t", "    ").splitlines()
    f = ImageFont.truetype(FONT, 15); lh = 21; pad = 18; bar = 40; foot = 28
    w = min(1500, max(900, int(max(f.getlength(l) for l in lines)) + 2 * pad))
    h = bar + len(lines) * lh + 2 * pad + foot
    im = Image.new("RGB", (w, h), (24, 26, 31)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, bar], fill=(45, 48, 56))
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]): d.ellipse([14 + i * 22, 13, 28 + i * 22, 27], fill=c)
    d.text((90, 10), "$ " + title, font=ImageFont.truetype(FONTB, 15), fill=(210, 214, 222))
    y = bar + pad
    for l in lines:
        col = (220, 223, 228)
        u = l.upper()
        if "PASS" in u or "TRUE" in u or "COMMITTED" in u or "RESULT:" in u: col = (130, 220, 140)
        if "FAIL" in u and "FAILED" not in u and "FAILOVER" not in u or "DEADLOCK" in u or "ROLLED BACK" in u or "LOST" in u: col = (255, 170, 110)
        if l.startswith("==") or l.startswith("--") or l.startswith("$"): col = (120, 190, 255)
        d.text((pad, y), l, font=f, fill=col); y += lh
    d.rectangle([0, h - foot, w, h], fill=(36, 38, 45))
    d.text((pad, h - foot + 5), f"Rendered from {pathlib.Path(txt_path).name} (real script output, not a live capture) | MIT 8103 | Hamzat Abdul-Basit 301930951",
           font=ImageFont.truetype(SANS, 12), fill=(150, 155, 165))
    im.save(png_path); print("wrote", png_path)

def er(png_path):
    tables = {
     "BRANCH": [("PK", "branch_id"), ("UK", "branch_name"), ("", "city"), ("", "state")],
     "CUSTOMER": [("PK", "customer_id"), ("", "full_name"), ("UK", "email"), ("UK", "phone"), ("UK", "bvn"), ("FK", "branch_id"), ("", "created_at")],
     "ACCOUNT": [("PK", "account_id"), ("UK", "account_number"), ("FK", "customer_id"), ("", "account_type"), ("", "balance_kobo  >= 0"), ("", "status"), ("", "opened_at")],
     "TRANSFER": [("PK", "transfer_id"), ("FK", "from_account_id"), ("FK", "to_account_id"), ("", "amount_kobo  > 0"), ("", "status"), ("UK", "reference"), ("", "created_at")],
     "TXN_LEDGER": [("PK", "txn_id"), ("FK", "account_id"), ("FK", "transfer_id (null)"), ("", "txn_type"), ("", "amount_kobo"), ("", "balance_after_kobo"), ("", "created_at")],
     "AUDIT_LOG": [("PK", "audit_id"), ("FK", "account_id"), ("", "event"), ("", "detail"), ("", "logged_at")],
    }
    pos = {"BRANCH": (20, 70), "CUSTOMER": (400, 70), "ACCOUNT": (790, 70), "TRANSFER": (1290, 70), "AUDIT_LOG": (400, 520), "TXN_LEDGER": (1000, 520)}
    W, HDR, RH = 290, 38, 28
    im = Image.new("RGB", (1620, 860), (255, 255, 255)); d = ImageDraw.Draw(im)
    fh, fr, fs = ImageFont.truetype(SANSB, 18), ImageFont.truetype(FONT, 15), ImageFont.truetype(SANS, 14)
    d.text((40, 18), "AfriPay Microfinance Bank - Entity Relationship Diagram (crow's-foot: 1 = one, N = many)", font=ImageFont.truetype(SANSB, 22), fill=(20, 40, 80))
    box = {}
    for n, cols in tables.items():
        x, y = pos[n]; h = HDR + RH * len(cols); box[n] = (x, y, x + W, y + h)
        d.rectangle([x, y, x + W, y + h], fill=(250, 251, 253), outline=(40, 70, 120), width=2)
        d.rectangle([x, y, x + W, y + HDR], fill=(40, 70, 120)); d.text((x + 12, y + 8), n, font=fh, fill="white")
        for i, (k, c) in enumerate(cols):
            yy = y + HDR + i * RH
            if k: d.text((x + 10, yy + 5), k, font=ImageFont.truetype(FONTB, 13), fill={"PK": (190, 60, 40), "FK": (30, 120, 70), "UK": (140, 100, 20)}[k])
            d.text((x + 50, yy + 4), c, font=fr, fill=(30, 30, 30))
    def mid(n, side):
        x0, y0, x1, y1 = box[n]; return {"r": (x1, (y0 + y1) // 2), "l": (x0, (y0 + y1) // 2), "b": ((x0 + x1) // 2, y1), "t": ((x0 + x1) // 2, y0)}[side]
    def tag(xy, t, col=(70, 70, 70)):
        w = int(fs.getlength(t)) + 8; x, y = xy
        d.rectangle([x, y, x + w, y + 20], fill="white"); d.text((x + 4, y + 2), t, font=fs, fill=col)
    def line(p, q, a, b, label=None, lp=None, ma=None, mb=None):
        d.line([p, q], fill=(60, 60, 60), width=2)
        tag(ma or (p[0] + 4, p[1] - 24), a, (190, 60, 40)); tag(mb or (q[0] - 22, q[1] - 24), b, (190, 60, 40))
        if label: tag(lp, label)
    line(mid("BRANCH", "r"), mid("CUSTOMER", "l"), "1", "N", "registers", (318, 160))
    line(mid("CUSTOMER", "r"), mid("ACCOUNT", "l"), "1", "N", "owns", (715, 160))
    ax1, ay0, ax2, ay1 = box["ACCOUNT"]; tx1, ty0, tx2, ty1 = box["TRANSFER"]
    line((ax2, ay0 + 120), (tx1, ty0 + 85), "1", "N", "sends (from)", (1115, ay0 + 58), (ax2 + 4, ay0 + 128), (tx1 - 24, ty0 + 58))
    line((ax2, ay0 + 175), (tx1, ty0 + 113), "1", "N", "receives (to)", (1108, ay0 + 195), (ax2 + 4, ay0 + 150), (tx1 - 24, ty0 + 118))
    line((ax1 + 60, ay1), (box["AUDIT_LOG"][0] + 200, box["AUDIT_LOG"][1]), "1", "N", "is audited by", (500, 405), (ax1 + 64, ay1 + 4), (box["AUDIT_LOG"][0] + 204, box["AUDIT_LOG"][1] - 26))
    line((ax1 + 230, ay1), (box["TXN_LEDGER"][0] + 90, box["TXN_LEDGER"][1]), "1", "N", "has entries", (940, 410), (ax1 + 234, ay1 + 4), (box["TXN_LEDGER"][0] + 94, box["TXN_LEDGER"][1] - 26))
    line(mid("TRANSFER", "b"), (box["TXN_LEDGER"][0] + 250, box["TXN_LEDGER"][1]), "1", "N", "produces 2 entries", (1300, 430), (mid("TRANSFER","b")[0] + 4, ty1 + 4), (box["TXN_LEDGER"][0] + 254, box["TXN_LEDGER"][1] - 26))
    d.text((40, 800), "Legend: PK primary key | FK foreign key | UK unique constraint.  Money stored as integer kobo.  Source: schema.sql", font=fs, fill=(90, 90, 90))
    im.save(png_path); print("wrote", png_path)

if __name__ == "__main__":
    for txt, png, title in JOBS:
        p = ROOT / txt; terminal(p, p.parent / png, title)
    er(ROOT / "portfolio-1-database-design/evidence/P1_ER_diagram.png")
