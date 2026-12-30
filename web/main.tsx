import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  ChartNoAxesCombined,
  Package,
  Users,
  Truck,
  Boxes,
  Wallet,
  Menu,
  CalendarDays,
  RefreshCw,
  IndianRupee,
  ShoppingBag,
  ArrowUpRight,
  Download,
  Search,
  ChevronLeft,
  ChevronRight,
  Store,
  TriangleAlert,
  ArrowRight,
  ChartColumnIncreasing,
} from "lucide-react";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import "./style.css";

type Row = Record<string, string | number | boolean | null>;
type Overview = {
  customers: number;
  buyers: number;
  latest_year: number;
  yoy: number | null;
  months: Row[];
  top_stores: Row[];
  stockouts: number;
  stock_date: string;
  purchases: number;
  late: number;
};
const pages = [
  { id: "overview", title: "Overview", icon: LayoutDashboard, group: "" },
  { id: "sales/monthly", title: "Sales", icon: ChartNoAxesCombined, group: "" },
  { id: "products", title: "Products", icon: Package, group: "category_name" },
  { id: "customers", title: "Customers", icon: Users, group: "segment" },
  { id: "suppliers", title: "Suppliers", icon: Truck, group: "" },
  { id: "inventory", title: "Inventory", icon: Boxes, group: "store_name" },
  { id: "expenses", title: "Expenses", icon: Wallet, group: "expense_type" },
];
const num = (v: number) =>
  v.toLocaleString("en-IN", { maximumFractionDigits: 2 });
const cash = (v: number) =>
  "₹" +
  (v >= 1e7
    ? (v / 1e7).toFixed(2) + " Cr"
    : v >= 1e5
      ? (v / 1e5).toFixed(2) + " L"
      : num(v));
const sum = (rows: Row[], key: string) =>
  rows.reduce((s, r) => s + Number(r[key]), 0);
const dt = (v: string) =>
  new Date(v + "T00:00:00").toLocaleDateString("en-GB", {
    month: "short",
    year: "2-digit",
  });
function Trend({ rows, fields }: { rows: Row[]; fields: string[] }) {
  const [field, set] = useState(fields[0]);
  const data = rows.map((r) => ({
    month: dt(String(r.month_start)),
    value: Number(r[field]),
  }));
  const format = (n: number) =>
    ["orders", "units"].includes(field) ? num(n) : cash(n);
  return (
    <section className="panel trend">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
        <h2>Monthly performance</h2>
        <div className="tabs">
          {fields.map((f) => (
            <button key={f} aria-pressed={field === f} onClick={() => set(f)}>
              {f === "gross_inr" ? "Sales" : f}
            </button>
          ))}
        </div>
      </div>
      <div style={{ height: 244 }}>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart
            data={data}
            margin={{ left: 0, right: 18, top: 10, bottom: 0 }}
          >
            <defs>
              <linearGradient id="tint" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#18ad93" stopOpacity={0.3} />
                <stop offset="100%" stopColor="#18ad93" stopOpacity={0.01} />
              </linearGradient>
            </defs>
            <CartesianGrid
              vertical={false}
              strokeDasharray="4 4"
              stroke="#e5ebe9"
            />
            <XAxis
              dataKey="month"
              minTickGap={24}
              tickLine={false}
              axisLine={false}
              tickMargin={10}
            />
            <YAxis
              tickFormatter={format}
              axisLine={false}
              tickLine={false}
              width={72}
              tickCount={5}
            />
            <Tooltip
              formatter={(v) => [
                format(Number(v)),
                field === "gross_inr" ? "Sales" : field,
              ]}
              contentStyle={{ borderRadius: 12 }}
            />
            <Area
              dataKey="value"
              type="monotone"
              stroke="#008874"
              fill="url(#tint)"
              strokeWidth={2.6}
              isAnimationActive={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}
function Ranking({
  rows,
  label,
  name,
  link,
}: {
  rows: Row[];
  label: string;
  name: string;
  link: string;
}) {
  return (
    <section className="panel">
      <div className="row">
        <h2>Top {label}</h2>
        <a href={"#" + link}>
          View all <ArrowRight size={15} />
        </a>
      </div>
      {rows.slice(0, 5).map((r, i) => (
        <div className="rank" key={i}>
          <span>0{i + 1}</span>
          <div>
            {String(r[name])}
            <div className="track">
              <div
                style={{
                  width:
                    (100 * Number(r.gross_inr)) / Number(rows[0].gross_inr) +
                    "%",
                }}
              />
            </div>
          </div>
          <b>{cash(Number(r.gross_inr))}</b>
        </div>
      ))}
    </section>
  );
}
function Home({ o, products }: { o: Overview; products: Row[] }) {
  const total = sum(o.months, "sales"),
    orders = sum(o.months, "orders");
  const stats = [
    {
      name: "Gross sales",
      value: cash(total),
      icon: IndianRupee,
      detail:
        o.yoy == null
          ? "No prior year"
          : (o.yoy > 0 ? "+" : "") +
            o.yoy +
            "% · " +
            o.latest_year +
            " vs prior year",
    },
    {
      name: "Orders",
      value: num(orders),
      icon: ShoppingBag,
      detail: "₹" + num(total / orders) + " per order",
    },
    {
      name: "Buying customers",
      value: num(o.buyers),
      icon: Users,
      detail: num(o.customers) + " registered",
    },
    {
      name: "Expenses",
      value: cash(sum(o.months, "expenses")),
      icon: Wallet,
      detail: "Operating costs",
    },
  ];
  return (
    <>
      <div className="stats">
        {stats.map(({ name, value, icon: Icon, detail }) => (
          <section key={name} className="panel">
            <div className="row">
              {name}
              <i>
                <Icon size={18} />
              </i>
            </div>
            <strong>{value}</strong>
            <small>{detail}</small>
          </section>
        ))}
      </div>
      <div className="middle">
        <Trend rows={o.months} fields={["sales", "orders", "expenses"]} />
        <section className="panel">
          <h2>Needs attention</h2>
          <a className="alert" href="#suppliers">
            <span>
              <Truck size={17} /> Late deliveries <ArrowUpRight size={16} />
            </span>
            <strong>{num((100 * o.late) / o.purchases)}%</strong>
            <small>
              {num(o.late)} of {num(o.purchases)} purchase orders
            </small>
          </a>
          <a className="alert" href="#inventory">
            <span>
              <TriangleAlert size={17} /> Out of stock{" "}
              <ArrowUpRight size={16} />
            </span>
            <strong>{o.stockouts}</strong>
            <small>Store–product pairs · {o.stock_date}</small>
          </a>
        </section>
      </div>
      <div className="duo">
        <Ranking
          rows={products}
          label="products"
          name="product_name"
          link="products"
        />
        <section className="panel">
          <div className="row">
            <h2>Top stores</h2>
            <Store size={18} />
          </div>
          {o.top_stores.map((r, i) => (
            <div key={i} className="rank">
              <span>0{i + 1}</span>
              <div>
                {String(r.store_name)}
                <div className="track">
                  <div
                    style={{
                      width:
                        (100 * Number(r.gross_inr)) /
                          Number(o.top_stores[0].gross_inr) +
                        "%",
                    }}
                  />
                </div>
              </div>
              <b>{cash(Number(r.gross_inr))}</b>
            </div>
          ))}
        </section>
      </div>
    </>
  );
}
function Report({ rows, page }: { rows: Row[]; page: (typeof pages)[number] }) {
  const [query, setQuery] = useState(""),
    [filter, setFilter] = useState(""),
    [index, jump] = useState(0);
  const [sort, order] = useState({ key: "", sign: 1 });
  const keys = Object.keys(rows[0]);
  const options = [...new Set(rows.map((r) => String(r[page.group])))].sort();
  const filtered = rows.filter(
    (r) =>
      (!filter || r[page.group] === filter) &&
      Object.values(r).join(" ").toLowerCase().includes(query.toLowerCase()),
  );
  if (sort.key)
    filtered.sort((a, b) => {
      const x = a[sort.key],
        y = b[sort.key];
      if (x == null || y == null) return Number(x == null) - Number(y == null);
      return (
        sort.sign *
        (Number.isFinite(+x) && Number.isFinite(+y)
          ? Number(x) - Number(y)
          : String(x).localeCompare(String(y)))
      );
    });
  function download() {
    const csv = [keys, ...filtered.map((r) => keys.map((k) => r[k]))]
      .map((row) =>
        row
          .map((v) => '"' + String(v ?? "").replaceAll('"', '""') + '"')
          .join(","),
      )
      .join("\r\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    a.download = page.title + ".csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 500);
  }
  return (
    <>
      {page.title === "Sales" && (
        <Trend rows={rows} fields={["gross_inr", "orders", "units"]} />
      )}
      <section className="panel">
        <div className="tools">
          <label>
            <Search size={17} />
            <input
              placeholder={"Search " + page.title.toLowerCase()}
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                jump(0);
              }}
            />
          </label>
          {page.group && (
            <select
              aria-label="Filter"
              value={filter}
              onChange={(e) => {
                setFilter(e.target.value);
                jump(0);
              }}
            >
              <option value="">
                All {page.group.replace("_name", "").replace("_type", "")}{" "}
                values
              </option>
              {options.map((o) => (
                <option key={o}>{o}</option>
              ))}
            </select>
          )}
          <button onClick={download} disabled={!filtered.length}>
            <Download size={16} /> Export CSV
          </button>
        </div>
        <div className="overflow-x-auto">
          <table>
            <thead>
              <tr>
                {keys.map((k) => (
                  <th key={k}>
                    <button
                      onClick={() => {
                        order({
                          key: k,
                          sign: sort.key === k ? -sort.sign : 1,
                        });
                        jump(0);
                      }}
                    >
                      {k.replaceAll("_", " ")}{" "}
                      {sort.key === k ? (sort.sign === 1 ? "↑" : "↓") : "↕"}
                    </button>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filtered.slice(index, index + 15).map((r, i) => (
                <tr key={i}>
                  {keys.map((k) => (
                    <td key={k}>
                      {r[k] == null
                        ? "—"
                        : k.endsWith("_inr")
                          ? "₹" + num(Number(r[k]))
                          : typeof r[k] === "boolean"
                            ? r[k]
                              ? "Yes"
                              : "No"
                            : String(r[k])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="row mt-4">
          <small>
            {filtered.length
              ? num(index + 1) +
                "–" +
                num(Math.min(index + 15, filtered.length)) +
                " of " +
                num(filtered.length)
              : "No matching records"}
          </small>
          <div className="flex gap-4">
            <button
              aria-label="Previous page"
              disabled={!index}
              onClick={() => jump(index - 15)}
            >
              <ChevronLeft />
            </button>
            <button
              aria-label="Next page"
              disabled={index + 15 >= filtered.length}
              onClick={() => jump(index + 15)}
            >
              <ChevronRight />
            </button>
          </div>
        </div>
      </section>
    </>
  );
}
function App() {
  const [hash, navigate] = useState(location.hash),
    [open, toggle] = useState(false),
    [year, select] = useState(""),
    [refresh, reload] = useState(0);
  const page = pages.find((p) => "#" + p.id === hash) ?? pages[0];
  const inventory = page.id === "inventory";
  const [data, set] = useState<{ rows: Row[]; overview?: Overview } | null>(
      null,
    ),
    [error, fail] = useState(false);
  useEffect(() => {
    function change() {
      navigate(location.hash);
      toggle(false);
      window.scrollTo(0, 0);
    }
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  useEffect(() => {
    const c = new AbortController();
    async function get(path: string) {
      const response = await fetch(
        "/api/v1/" + path + (year && !inventory ? "?year=" + year : ""),
        { signal: c.signal },
      );
      if (!response.ok) throw Error();
      return response.json();
    }
    set(null);
    fail(false);
    Promise.all(
      page === pages[0] ? [get("products"), get("overview")] : [get(page.id)],
    )
      .then(([rows, overview]) => {
        if (!c.signal.aborted) set({ rows, overview });
      })
      .catch(() => {
        if (!c.signal.aborted) fail(true);
      });
    return () => c.abort();
  }, [page, year, refresh]);
  return (
    <>
      {open && (
        <button
          aria-label="Close menu"
          className="shade"
          onClick={() => toggle(false)}
        />
      )}
      <aside className={open ? "open" : ""}>
        <div className="logo">
          <i>
            <ChartColumnIncreasing />
          </i>
          IntelliOps
        </div>
        <nav>
          {pages.map(({ id, title, icon: Icon }, i) => (
            <div key={id}>
              {(i === 0 || i === 4) && (
                <h3>{i ? "Operations" : "Analytics"}</h3>
              )}
              <a
                aria-current={page.id === id ? "page" : undefined}
                href={"#" + id}
                onClick={() => toggle(false)}
              >
                <Icon size={18} />
                {title}
              </a>
            </div>
          ))}
        </nav>
        <footer>
          <Store size={18} /> Retail workspace
          <br />
          Synthetic data · INR
        </footer>
      </aside>
      <main>
        <header>
          <button
            aria-label="Open menu"
            className="menu"
            onClick={() => toggle(true)}
          >
            <Menu />
          </button>
          <span className="crumb">
            Workspace &nbsp; / &nbsp; <b>{page.title}</b>
          </span>
          <label>
            <CalendarDays size={17} />
            <select
              disabled={inventory}
              aria-label="Reporting period"
              value={inventory ? "snapshot" : year}
              onChange={(e) => select(e.target.value)}
            >
              {inventory ? (
                <option value="snapshot">Dec 2025 snapshot</option>
              ) : (
                <>
                  <option value="">All years</option>
                  <option>2025</option>
                  <option>2024</option>
                  <option>2023</option>
                </>
              )}
            </select>
          </label>
          <button
            className="refresh"
            aria-label="Refresh data"
            onClick={() => reload((n) => n + 1)}
          >
            <RefreshCw size={17} />
          </button>
        </header>
        <article>
          <div>
            <h1>{page === pages[0] ? "Executive overview" : page.title}</h1>
            <p>
              {inventory
                ? "Stock balances on 31 December 2025"
                : (year || "2023 – 2025") +
                  "   ·   Synthetic retail data   ·   INR"}
            </p>
          </div>
          {error ? (
            <section className="panel">
              Cannot load data. Check FastAPI on port 8000.{" "}
              <button onClick={() => reload((n) => n + 1)}>Retry</button>
            </section>
          ) : !data ? (
            <p role="status">Loading {page.title.toLowerCase()}…</p>
          ) : !data.rows.length ? (
            <p>No data for this period.</p>
          ) : data.overview ? (
            <Home products={data.rows} o={data.overview} />
          ) : (
            <Report rows={data.rows} page={page} />
          )}
        </article>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
