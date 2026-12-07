/* app.js — interaksi & render per halaman (prototipe) */
(function () {
  const D = window.DEMO;

  // ---------- helpers ----------
  const rp  = n => "Rp" + Math.round(n).toLocaleString("id-ID");
  const rpShort = n => {
    if (n >= 1e9) return "Rp" + (n/1e9).toLocaleString("id-ID",{maximumFractionDigits:1}) + " M";
    if (n >= 1e6) return "Rp" + (n/1e6).toLocaleString("id-ID",{maximumFractionDigits:0}) + " jt";
    return "Rp" + n.toLocaleString("id-ID");
  };
  const tglID = s => {
    const [y,m,d] = s.split("-");
    const bln = ["Jan","Feb","Mar","Apr","Mei","Jun","Jul","Agu","Sep","Okt","Nov","Des"];
    return `${+d} ${bln[+m-1]} ${y}`;
  };
  window.FMT = { rp, rpShort, tglID };
  const icon = p => `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${p}</svg>`;
  const upI   = icon('<path d="M7 17L17 7M7 7h10v10"/>');
  const downI = icon('<path d="M7 7l10 10M17 7v10H7"/>');
  const fileI = icon('<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>');

  const page = document.body.dataset.page;
  if (page === "dashboard") renderDashboard();
  if (page === "transaksi") renderTransaksi();
  if (page === "laporan")   renderLaporan();

  // ================= DASHBOARD =================
  function renderDashboard() {
    const k = D.kpi;
    const card = (cls, ic, label, val, delta) => {
      const up = delta >= 0;
      return `<div class="kpi ${cls}">
        <div class="k-top">
          <span class="k-label">${label}</span>
          <span class="k-ic">${ic}</span>
        </div>
        <div class="k-val">${rp(val)}</div>
        <span class="delta ${up?'up':'down'}">${up?upI:downI}${up?'+':''}${delta.toLocaleString("id-ID")}% vs bln lalu</span>
      </div>`;
    };
    document.getElementById("kpis").innerHTML =
      card("in",  icon('<path d="M12 19V5M5 12l7-7 7 7"/>'), "Pemasukan Bulan Ini", k.pemasukan.value, k.pemasukan.delta) +
      card("out", icon('<path d="M12 5v14M5 12l7 7 7-7"/>'), "Pengeluaran Bulan Ini", k.pengeluaran.value, k.pengeluaran.delta) +
      card("bal", icon('<rect x="3" y="6" width="18" height="13" rx="2"/><path d="M3 10h18"/>'), "Saldo Kas", k.saldo.value, k.saldo.delta) +
      card("net", icon('<path d="M3 3v18h18"/><path d="M7 14l4-4 3 3 4-6"/>'), "Selisih Bulan Ini", k.selisih.value, k.selisih.delta);

    if (window.initDashboardCharts) window.initDashboardCharts();
  }

  // ================= TRANSAKSI =================
  function renderTransaksi() {
    let rows = D.transaksi.slice();
    let filter = "ALL", q = "";

    const body = document.getElementById("trx-body");
    const draw = () => {
      const list = rows.filter(t =>
        (filter === "ALL" || t.tipe === filter) &&
        (q === "" || (t.nomor+t.kategori+t.pihak+t.proyek).toLowerCase().includes(q))
      );
      body.innerHTML = list.map(t => {
        const inc = t.tipe === "IN";
        const bukti = t.bukti > 0
          ? `<span class="chip-file">${fileI}${t.bukti}</span>`
          : `<span class="muted">—</span>`;
        return `<tr>
          <td class="mono">${t.nomor}</td>
          <td>${tglID(t.tanggal)}</td>
          <td><span class="badge ${inc?'in':'out'}">${inc?'Pemasukan':'Pengeluaran'}</span></td>
          <td>${t.kategori}<div class="muted" style="font-size:12px">${t.pihak} · ${t.proyek}</div></td>
          <td><span class="badge method">${t.metode}</span></td>
          <td style="text-align:center">${bukti}</td>
          <td class="amt ${inc?'in':'out'}">${inc?'+':'−'}${rp(t.jumlah)}</td>
        </tr>`;
      }).join("") || `<tr><td colspan="7" class="muted" style="text-align:center;padding:40px">Tidak ada transaksi.</td></tr>`;
    };
    draw();

    document.querySelectorAll(".seg button").forEach(b =>
      b.addEventListener("click", () => {
        document.querySelectorAll(".seg button").forEach(x => x.classList.remove("active"));
        b.classList.add("active"); filter = b.dataset.f; draw();
      }));
    document.getElementById("trx-search").addEventListener("input", e => { q = e.target.value.toLowerCase(); draw(); });

    // modal
    const bg = document.getElementById("modal");
    const open = () => bg.classList.add("show");
    const close = () => bg.classList.remove("show");
    document.getElementById("btn-add").addEventListener("click", open);
    document.getElementById("modal-close").addEventListener("click", close);
    document.getElementById("modal-cancel").addEventListener("click", close);
    bg.addEventListener("click", e => { if (e.target === bg) close(); });
    document.getElementById("modal-save").addEventListener("click", () => {
      const tipe = document.getElementById("f-tipe").value;
      const jumlah = +document.getElementById("f-jumlah").value || 0;
      const kategori = document.getElementById("f-kategori").value;
      const desk = document.getElementById("f-desk").value || "Transaksi baru";
      const n = rows.filter(r => r.tipe===tipe).length + 1;
      rows.unshift({
        nomor:`${tipe}-2026-${String(10+n).padStart(4,"0")}`,
        tanggal:"2026-12-06", tipe, kategori, pihak:desk, proyek:"—",
        metode:document.getElementById("f-metode").value, jumlah, bukti:0
      });
      close(); draw();
    });
  }

  // ================= LAPORAN =================
  function renderLaporan() {
    const totalIn  = D.pemasukanBulanan.reduce((a,b)=>a+b,0);
    const totalOut = D.pengeluaranBulanan.reduce((a,b)=>a+b,0);
    const sum = (cls,label,val,sub) =>
      `<div class="kpi ${cls}"><div class="k-top"><span class="k-label">${label}</span></div>
       <div class="k-val">${rp(val)}</div><span class="muted" style="font-size:13px">${sub}</span></div>`;
    document.getElementById("rep-sum").innerHTML =
      sum("in","Total Pemasukan (2026)", totalIn, "12 bulan berjalan") +
      sum("out","Total Pengeluaran (2026)", totalOut, "12 bulan berjalan") +
      sum("bal","Selisih (Laba Kas)", totalIn-totalOut, "pemasukan − pengeluaran") +
      sum("net","Rasio Efisiensi", 0, `${Math.round(totalOut/totalIn*100)}% pengeluaran thd pemasukan`);
    document.querySelector("#rep-sum .kpi.net .k-val").textContent = Math.round((totalIn-totalOut)/totalIn*100) + "%";

    // tabel per layanan
    const tot = D.layanan.reduce((a,b)=>a+b.value,0);
    document.getElementById("rep-cat").innerHTML = D.layanan
      .slice().sort((a,b)=>b.value-a.value)
      .map((l,i)=>`<tr>
        <td><span class="sw-inline" style="background:var(--s${i+1})"></span>${l.label}</td>
        <td class="amt in">${rp(l.value)}</td>
        <td class="mono" style="text-align:right">${Math.round(l.value/tot*100)}%</td>
      </tr>`).join("");

    if (window.initLaporanChart) window.initLaporanChart();
  }
})();
