"""Run each query before and after indexing; record EXPLAIN QUERY PLAN, row counts and median timing."""
import re, sqlite3, statistics, time, pathlib, sys
import seed

HERE = pathlib.Path(__file__).resolve().parent
EVID = HERE / "evidence"; EVID.mkdir(exist_ok=True)

def load_queries():
    text = (HERE / "queries.sql").read_text()
    out = []
    for block in re.split(r"-- name: ", text)[1:]:
        name, _, rest = block.partition("\n")
        sql = "\n".join(l for l in rest.splitlines() if not l.startswith("--")).strip().rstrip(";")
        out.append((name.strip(), sql))
    return out

def plan(con, sql):
    return [r[3] for r in con.execute("EXPLAIN QUERY PLAN " + sql)]

def timeit(con, sql, runs=5):
    ts = []
    for _ in range(runs):
        t = time.perf_counter(); rows = con.execute(sql).fetchall(); ts.append((time.perf_counter() - t) * 1000)
    return statistics.median(ts), len(rows)

def main():
    con = seed.build()
    qs = load_queries()
    report, results = [], {}
    def run(label):
        report.append(f"\n################ {label} ################")
        for name, sql in qs:
            ms, n = timeit(con, sql)
            p = plan(con, sql)
            results.setdefault(name, {})[label] = ms
            report.append(f"\n--- {name}  | rows={n} | median={ms:.2f} ms\n" + "\n".join("   PLAN: " + x for x in p))
    run("BEFORE")
    con.executescript((HERE / "indexes.sql").read_text())
    run("AFTER")
    summary = ["\n================ SUMMARY (median ms of 5 runs, 200,000 ledger rows) ================",
               f"{'Query':24}{'Before':>10}{'After':>10}{'Speed-up':>10}"]
    for name, r in results.items():
        summary.append(f"{name:24}{r['BEFORE']:>10.2f}{r['AFTER']:>10.2f}{r['BEFORE']/r['AFTER']:>9.1f}x")
    text = "\n".join(report + summary)
    print(text)
    (EVID / "execution_plans_and_timings.txt").write_text(text, encoding="utf-8")

if __name__ == "__main__":
    main()
