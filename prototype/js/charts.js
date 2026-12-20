/* charts.js — konfigurasi Chart.js untuk prototipe */
(function () {
  const D = window.DEMO;
  const C = { green:"#0AAC23", red:"#DC3C3D", s:["#257DE0","#F47230","#00B894","#F2A600","#EE7FAC"],
              ink:"#12324A", muted:"#64788A", grid:"#E7EDEF" };

  function ready(fn){ if (window.Chart){fn();} else {
    document.getElementById("chart-fallback")?.removeAttribute("hidden");
  }}

  const money = n => window.FMT.rp(n);
  const moneyShort = n => window.FMT.rpShort(n);

  function baseDefaults(){
    Chart.defaults.font.family = 'system-ui,-apple-system,"Segoe UI",sans-serif';
    Chart.defaults.font.size = 13;
    Chart.defaults.color = C.muted;
  }

  // legenda HTML (identitas tidak hanya lewat warna — ada teks + nilai)
  function htmlLegend(elId, items){
    document.getElementById(elId).innerHTML = items.map(it =>
      `<div class="li"><span class="sw" style="background:${it.color}"></span>
       <span>${it.label}</span><span class="val">${it.val}</span></div>`).join("");
  }

  // ---------- DASHBOARD ----------
  window.initDashboardCharts = function(){ ready(function(){
    baseDefaults();

    // 1) Bar: alur kas bulanan
    new Chart(document.getElementById("chartAlur"), {
      type:"bar",
      data:{ labels:D.months, datasets:[
        { label:"Pemasukan",   data:D.pemasukanBulanan,   backgroundColor:C.green, borderRadius:4, maxBarThickness:18 },
        { label:"Pengeluaran", data:D.pengeluaranBulanan, backgroundColor:C.red,   borderRadius:4, maxBarThickness:18 }
      ]},
      options:{ responsive:true, maintainAspectRatio:false,
        plugins:{ legend:{ position:"bottom", labels:{ usePointStyle:true, pointStyle:"rectRounded", padding:18, color:C.ink } },
          tooltip:{ callbacks:{ label:c=>` ${c.dataset.label}: ${money(c.parsed.y)}` } } },
        scales:{ x:{ grid:{display:false}, border:{display:false} },
          y:{ beginAtZero:true, border:{display:false}, grid:{color:C.grid},
              ticks:{ callback:v=>moneyShort(v) } } } }
    });

    // 2) Doughnut: pendapatan per layanan
    const tot = D.layanan.reduce((a,b)=>a+b.value,0);
    new Chart(document.getElementById("chartLayanan"), {
      type:"doughnut",
      data:{ labels:D.layanan.map(l=>l.label),
        datasets:[{ data:D.layanan.map(l=>l.value), backgroundColor:C.s, borderColor:"#fff", borderWidth:2 }] },
      options:{ responsive:true, maintainAspectRatio:false, cutout:"60%",
        plugins:{ legend:{display:false},
          tooltip:{ callbacks:{ label:c=>` ${money(c.parsed)} (${Math.round(c.parsed/tot*100)}%)` } } } }
    });
    htmlLegend("legendLayanan", D.layanan.map((l,i)=>({ color:C.s[i], label:l.label, val:Math.round(l.value/tot*100)+"%" })));

    // 3) Doughnut: pemasukan vs pengeluaran (bulan ini)
    const masuk=D.kpi.pemasukan.value, keluar=D.kpi.pengeluaran.value, t2=masuk+keluar;
    new Chart(document.getElementById("chartMK"), {
      type:"doughnut",
      data:{ labels:["Pemasukan","Pengeluaran"],
        datasets:[{ data:[masuk,keluar], backgroundColor:[C.green,C.red], borderColor:"#fff", borderWidth:2 }] },
      options:{ responsive:true, maintainAspectRatio:false, cutout:"60%",
        plugins:{ legend:{display:false},
          tooltip:{ callbacks:{ label:c=>` ${money(c.parsed)} (${Math.round(c.parsed/t2*100)}%)` } } } }
    });
    htmlLegend("legendMK", [
      { color:C.green, label:"Pemasukan",   val:money(masuk) },
      { color:C.red,   label:"Pengeluaran", val:money(keluar) }
    ]);
  });};

  // ---------- LAPORAN ----------
  window.initLaporanChart = function(){ ready(function(){
    baseDefaults();
    new Chart(document.getElementById("chartLaporan"), {
      type:"bar",
      data:{ labels:D.months, datasets:[
        { label:"Pemasukan",   data:D.pemasukanBulanan,   backgroundColor:C.green, borderRadius:4, maxBarThickness:16 },
        { label:"Pengeluaran", data:D.pengeluaranBulanan, backgroundColor:C.red,   borderRadius:4, maxBarThickness:16 }
      ]},
      options:{ responsive:true, maintainAspectRatio:false,
        plugins:{ legend:{ position:"bottom", labels:{ usePointStyle:true, pointStyle:"rectRounded", padding:18, color:C.ink } },
          tooltip:{ callbacks:{ label:c=>` ${c.dataset.label}: ${money(c.parsed.y)}` } } },
        scales:{ x:{ grid:{display:false}, border:{display:false} },
          y:{ beginAtZero:true, border:{display:false}, grid:{color:C.grid}, ticks:{ callback:v=>moneyShort(v) } } } }
    });
  });};
})();
