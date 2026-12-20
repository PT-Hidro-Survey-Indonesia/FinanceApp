/* layout.js — membangun sidebar + topbar yang dipakai semua halaman */
(function () {
  const ICON = {
    dashboard:'<path d="M3 13h8V3H3zM13 21h8V3h-8zM3 21h8v-6H3z"/>',
    transaksi:'<path d="M3 7h18M3 12h18M3 17h18"/><circle cx="7" cy="7" r="0"/>',
    arrows:'<path d="M7 7h11l-3-3M17 17H6l3 3"/>',
    laporan:'<path d="M4 4v16h16"/><path d="M8 14l3-4 3 2 4-6"/>',
    klien:'<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/>',
    proyek:'<path d="M3 7h18v13H3z"/><path d="M8 7V4h8v3"/>',
    logout:'<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5"/><path d="M21 12H9"/>',
    calendar:'<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>'
  };
  const svg = (p, cls='') =>
    `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${p}</svg>`;

  const LOGO = `<svg class="logo" viewBox="0 0 48 48" fill="none">
    <rect x="4" y="4" width="40" height="40" rx="13" fill="#0E8C8C"/>
    <path d="M24 13c5 6 8 9.5 8 14a8 8 0 1 1-16 0c0-4.5 3-8 8-14z" fill="#fff"/>
    <path d="M24 31a4 4 0 0 1-4-4" stroke="#0E8C8C" stroke-width="2" stroke-linecap="round"/>
  </svg>`;

  const NAV = [
    { id:'dashboard', label:'Dashboard', href:'index.html',     icon:'dashboard' },
    { id:'transaksi', label:'Transaksi', href:'transaksi.html', icon:'arrows' },
    { id:'laporan',   label:'Laporan',   href:'laporan.html',   icon:'laporan' },
    { sep:true },
    { id:'klien',     label:'Klien',     href:'#',              icon:'klien' },
    { id:'proyek',    label:'Proyek',    href:'#',              icon:'proyek' }
  ];

  const D = window.DEMO;
  const active = document.body.dataset.page;

  const navHtml = NAV.map(n => n.sep
    ? '<div class="sep"></div>'
    : `<a href="${n.href}" class="${n.id===active?'active':''}">${svg(ICON[n.icon])}<span>${n.label}</span></a>`
  ).join('');

  const sidebar = document.createElement('aside');
  sidebar.className = 'sidebar';
  sidebar.innerHTML = `
    <div class="brand">${LOGO}<span class="name">${D.company}</span></div>
    <nav class="nav">${navHtml}</nav>
    <div class="side-foot">
      <div class="userbox">
        <div class="avatar">${D.user.initial}</div>
        <div>
          <div class="u-name">${D.user.name}</div>
          <div class="u-role">${D.user.role}</div>
        </div>
      </div>
    </div>`;

  const main = document.querySelector('.main');
  const topbar = document.createElement('div');
  topbar.className = 'topbar';
  topbar.innerHTML = `
    <div>
      <h1>${document.body.dataset.title || 'Dashboard'}</h1>
      <div class="sub">${D.tagline}</div>
    </div>
    <div class="datepill">${svg(ICON.calendar)}<span>${D.periodLabel}</span></div>`;

  document.body.prepend(sidebar);
  main.prepend(topbar);
})();
