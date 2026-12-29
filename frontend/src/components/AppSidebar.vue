<template>
  <aside
    class="flex flex-col h-screen flex-shrink-0 transition-all duration-200 overflow-hidden z-40 border-r text-sm
           bg-ks-700 border-ks-800 text-white/65"
    :class="collapsed ? 'w-14' : 'w-64'"
  >
    <!-- Kopf: Logo + Name, Einklappen -->
    <div class="flex flex-col gap-3 p-3 pb-2 flex-shrink-0">
      <div class="flex items-center gap-2.5">
        <img src="/logo.svg" alt="" class="w-7 h-7 flex-shrink-0" />
        <div v-show="!collapsed" class="leading-tight min-w-0 overflow-hidden me-auto">
          <div class="text-white font-bold tracking-wide text-[0.9375rem] whitespace-nowrap">Strippenwerk</div>
          <div class="text-white/50 text-[10px] italic whitespace-nowrap" :title="$t('Patchplanung – Soll und Ist der Verkabelung')">– so isses.</div>
        </div>
        <button @click="collapsed = !collapsed"
          class="p-1.5 rounded-md text-white/60 hover:text-white hover:bg-white/10 transition-colors flex-shrink-0"
          :class="collapsed ? 'hidden' : ''" :title="$t('Einklappen')">
          <svg class="w-[18px] h-[18px]" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><rect width="18" height="18" x="3" y="3" rx="2"/><path d="M9 3v18"/></svg>
        </button>
      </div>
      <button v-if="collapsed" @click="collapsed = false" class="mx-auto p-1.5 rounded-md text-white/60 hover:text-white hover:bg-white/10" :title="$t('Aufklappen')">
        <svg class="w-[18px] h-[18px]" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><rect width="18" height="18" x="3" y="3" rx="2"/><path d="M9 3v18"/></svg>
      </button>

      <!-- Schnellsuche -->
      <button @click="$emit('open-search')" :title="$t('Suche (Strg+K oder /)')"
        class="flex items-center gap-2 rounded-lg border border-white/15 bg-white/10 hover:bg-white/20 text-white/70 hover:text-white transition-colors p-1.5 ps-2">
        <svg class="w-4 h-4 flex-shrink-0" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M21 21l-4.35-4.35M17 11a6 6 0 11-12 0 6 6 0 0112 0z"/></svg>
        <span v-show="!collapsed" class="flex-1 text-left whitespace-nowrap">{{ $t('Suchen …') }}</span>
        <span v-show="!collapsed" class="inline-flex gap-0.5">
          <kbd class="text-[11px] rounded-md border border-white/20 text-white/50 px-1.5">Strg</kbd>
          <kbd class="text-[11px] rounded-md border border-white/20 text-white/50 px-1.5">K</kbd>
        </span>
      </button>
    </div>

    <!-- Navigation: gruppiert, Gruppen einklappbar -->
    <nav class="flex-1 overflow-y-auto overflow-x-hidden p-3 pt-1 flex flex-col gap-0.5">
      <template v-if="collapsed">
        <NavLink v-for="link in flatLinks" :key="link.to" :link="link" :collapsed="true" />
      </template>
      <template v-else v-for="item in tree" :key="item.key">
        <NavLink v-if="!item.children" :link="item.link" :collapsed="false" />
        <div v-else>
          <button type="button" @click="toggleGroup(item.key)" :aria-expanded="isOpen(item.key)"
            class="relative flex w-full items-center gap-2 rounded-lg p-2 ps-2 text-start transition-colors hover:bg-white/10 hover:text-white"
            :class="hasActive(item) && !isOpen(item.key) ? 'text-white font-medium' : ''">
            <span class="flex-1 truncate">{{ item.label }}</span>
            <svg class="w-4 h-4 flex-shrink-0 transition-transform" :class="isOpen(item.key) ? 'rotate-90' : ''" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 6l6 6-6 6"/></svg>
          </button>
          <div v-show="isOpen(item.key)" class="relative ms-2.5 ps-1 flex flex-col gap-0.5 before:content-[''] before:absolute before:w-px before:inset-y-1 before:left-0 before:bg-white/20">
            <NavLink v-for="link in item.children" :key="link.to" :link="link" :collapsed="false" nested />
          </div>
        </div>
      </template>
    </nav>

    <!-- Unten -->
    <div class="border-t border-white/10 px-2 py-2 flex-shrink-0 space-y-1">
      <div class="flex items-center" :class="collapsed ? 'flex-col gap-1' : 'justify-between'">
        <button @click="toggleTheme"
          class="p-1.5 rounded text-white/60 hover:text-white hover:bg-white/10 transition-colors"
          :title="isDark ? $t('Light Mode') : $t('Dark Mode')">
          <svg class="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
            <path v-if="isDark" fill-rule="evenodd" clip-rule="evenodd"
              d="M10 2a1 1 0 011 1v1a1 1 0 11-2 0V3a1 1 0 011-1zm4 8a4 4 0 11-8 0 4 4 0 018 0zm-.464 4.95l.707.707a1 1 0 001.414-1.414l-.707-.707a1 1 0 00-1.414 1.414zm2.12-10.607a1 1 0 010 1.414l-.706.707a1 1 0 11-1.414-1.414l.707-.707a1 1 0 011.414 0zM17 11a1 1 0 100-2h-1a1 1 0 100 2h1zm-7 4a1 1 0 011 1v1a1 1 0 11-2 0v-1a1 1 0 011-1zM5.05 6.464A1 1 0 106.465 5.05l-.708-.707a1 1 0 00-1.414 1.414l.707.707zm1.414 8.486l-.707.707a1 1 0 01-1.414-1.414l.707-.707a1 1 0 011.414 1.414zM4 11a1 1 0 100-2H3a1 1 0 000 2h1z"/>
            <path v-else d="M17.293 13.293A8 8 0 016.707 2.707a8.001 8.001 0 1010.586 10.586z"/>
          </svg>
        </button>

        <button @click="$emit('toggle-help')"
          class="p-1.5 rounded text-white/60 hover:text-white hover:bg-white/10 transition-colors font-bold text-[15px] leading-none w-7 h-7"
          :title="$t('Hilfe (F1)')">?</button>

        <button @click="$emit('open-profile')"
          class="p-1.5 rounded text-white/60 hover:text-white hover:bg-white/10 transition-colors"
          :title="$t('Mein Profil – Passwort ändern')">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
              d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"/>
          </svg>
        </button>

        <button @click="doLogout"
          class="p-1.5 rounded text-white/60 hover:text-white hover:bg-white/10 transition-colors" :title="$t('Abmelden')">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
              d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"/>
          </svg>
        </button>
      </div>

      <button v-if="!collapsed" @click="$emit('open-profile')" class="group w-full text-left px-1 pb-0.5" :title="$t('Mein Profil – Passwort ändern')">
        <div class="text-white/40 group-hover:text-white/80 text-[10px] uppercase tracking-wide truncate transition-colors">
          {{ user.username }}<span v-if="roleText"> · {{ roleText }}</span> <span class="opacity-60">⚙</span>
        </div>
      </button>
    </div>
  </aside>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import NavLink from './SidebarNavLink.vue'
import { canSee, api, clearToken, isAdmin, hasRole, canAdministerUsers, getUser } from '../api.js'
import { roleLabel } from '../ui.js'
import { t } from '../i18n.js'

defineEmits(['open-profile', 'toggle-help', 'open-search'])
const router = useRouter()
const collapsed = ref(false)
const isDark = ref(false)
const user = getUser()
const roleText = computed(() => (user.roles || []).map(roleLabel).join(', '))

const IC = {
  dash:   'M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6',
  site:   'M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0zM15 11a3 3 0 11-6 0 3 3 0 016 0z',
  device: 'M5 12h14M5 12a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v4a2 2 0 01-2 2M5 12a2 2 0 00-2 2v4a2 2 0 002 2h14a2 2 0 002-2v-4a2 2 0 00-2-2m-2-4h.01M17 16h.01',
  vlan: 'M4 7h16M4 12h16M4 17h10M17 15l3 3-3 3',
  clock: 'M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z',
  capacity: 'M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z',
  rack:   'M4 6h16M4 10h16M4 14h16M4 18h16M7 4v16M17 4v16',
  catalog: 'M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10',
  cleanup: 'M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16',
  compare: 'M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z',
  phone:  'M3 5a2 2 0 012-2h3.28a1 1 0 01.948.684l1.498 4.493a1 1 0 01-.502 1.21l-2.257 1.13a11.042 11.042 0 005.516 5.516l1.13-2.257a1 1 0 011.21-.502l4.493 1.498a1 1 0 01.684.949V19a2 2 0 01-2 2h-1C9.716 21 3 14.284 3 6V5z',
  wan:    'M3.055 11H5a2 2 0 012 2v1a2 2 0 002 2 2 2 0 012 2v2.945M8 3.935V5.5A2.5 2.5 0 0010.5 8h.5a2 2 0 012 2 2 2 0 104 0 2 2 0 012-2h1.064M15 20.488V18a2 2 0 012-2h3.064M21 12a9 9 0 11-18 0 9 9 0 0118 0z',
  energy: 'M13 10V3L4 14h7v7l9-11h-7z',
  ot: 'M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z M15 12a3 3 0 11-6 0 3 3 0 016 0z',
  building: 'M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4',
  security: 'M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z',
  reserve: 'M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z',
  inspect: 'M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2zm4-5l2 2 4-4',
  order:  'M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4',
  import: 'M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12',
  admin:  'M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065zM15 12a3 3 0 11-6 0 3 3 0 016 0z',
}

const allLinks = [
  { to: '/dashboard',   label: 'Übersicht',   icon: IC.dash,   desc: 'Kennzahlen und letzte Importe' },
  { to: '/sites',       label: 'Standorte',   icon: IC.site,   desc: 'Standorte, Gebäude, Räume und Racks' },
  { to: '/devices',     label: 'Geräte',      icon: IC.device, desc: 'Geräte mit Ports, Patchfelder und Dosen' },
  { to: '/racks',       label: 'Racks',       icon: IC.rack,   desc: 'Schrankansicht mit Höheneinheiten' },
  { to: '/vlans',       label: 'VLANs & Profile', icon: IC.vlan, desc: 'VLAN-Katalog und Portprofile (Dokumentation)', area: 'lan' },
  { to: '/capacity',    label: 'Kapazität',   icon: IC.capacity, desc: 'Freie Ports und Höheneinheiten, Engpässe' },
  { to: '/timetravel',  label: 'Zeitreise',   icon: IC.clock, desc: 'Verkabelung zu einem Zeitpunkt, Änderungen zwischen zwei Zeitpunkten', area: 'lan' },
  { to: '/compare',     label: 'Soll/Ist',    icon: IC.compare, desc: 'Dokumentierte Verkabelung gegen LLDP/CDP-Nachbarn abgleichen', area: 'lan' },
  { to: '/cleanup',     label: 'Aufräumen',   icon: IC.cleanup, desc: 'Vorläufige Kabel, tote Patchungen, abgelaufene Reservierungen, liegengebliebene Aufträge', area: 'lan' },
  { to: '/wan',         label: 'WAN',         icon: IC.wan,    desc: 'WAN-Verbindungen: Provider, Leitungen, Verträge', area: 'wan' },
  { to: '/energy',      label: 'Energie',     icon: IC.energy, desc: 'Einspeisungen, Transformatoren, Verteiler, USV, Sicherungen und Starkstromkabel', area: 'energy' },
  { to: '/ot',          label: 'OT / Anlagennetz', icon: IC.ot, desc: 'Steuerungen, Bedienpanels, I/O-Module, Antriebe und Industrie-Verkabelung', area: 'ot' },
  { to: '/building',    label: 'Gebäudetechnik', icon: IC.building, desc: 'Gebäudeautomation, Klima, Lüftung, Licht, Sensoren und Zähler', area: 'building' },
  { to: '/security',    label: 'Sicherheitstechnik', icon: IC.security, desc: 'Brandmelde- und Einbruchmeldeanlagen, Zutritt und Video', area: 'security' },
  { to: '/telephony',   label: 'Telefonie',   icon: IC.phone,  desc: 'SIP-Trunks: Provider, Kanäle, Rufnummern, SBC und TK-Anlage', area: 'telephony' },
  { to: '/catalog',     label: 'Katalog',     icon: IC.catalog, desc: 'Gerätemodelle mit Port-Vorlagen und Kabelarten' },
  { to: '/cablelist', label: 'Kabelliste', icon: IC.catalog, desc: 'Kabelbündel und feste Kabel, ohne Patchkabel' },
  { to: '/bundles', label: 'Kabelbündel', icon: IC.reserve, desc: 'Trunks und Leerrohre gruppieren', roleAny: ['planer','freigeber','techniker','viewer','admin'] },
  { to: '/reservations', label: 'Reservierungen', icon: IC.reserve, desc: 'Ports für Projekte freihalten', roleAny: ['planer','freigeber','techniker','viewer','admin'] },
  { to: '/workorders',  label: 'Patchaufträge', icon: IC.order, desc: 'Patchaufträge planen, freigeben und ausführen', roleAny: ['planer','freigeber','techniker','viewer','admin'] },
  { to: '/ansprechpartner', label: 'Ansprechpartner', icon: IC.site, desc: 'Verantwortliche und Kontakte aller Standorte, Räume und WAN-Leitungen mit Filtern' },
  { to: '/inspections', label: 'Prüffristen', icon: IC.inspect, desc: 'Fällige und überfällige Wartungen und Prüfungen aller Geräte' },
  { to: '/contracts', label: 'Wartungsverträge', icon: IC.catalog, desc: 'Verträge mit Wartungsfirmen: Laufzeit, Kündigungstermine, abgedeckte Geräte' },
  { to: '/reports',     label: 'Berichte',    icon: IC.catalog, desc: 'Berichtsvorlagen: Listen als CSV oder PDF mit festen Spalten' },
  { to: '/import',      label: 'Import',      icon: IC.import, desc: 'Geräte und Ports aus CSV, JSON oder Checkmk importieren', adminOnly: true },
  { to: '/admin',       label: 'Verwaltung',  icon: IC.admin,  desc: 'Benutzer und Rechte, API-Zugänge, AD-Anmeldung, Zertifikat und Audit-Log', userAdmin: true },
]
const visibleLinks = computed(() => allLinks.filter(l => {
  if (l.area && !canSee(l.area)) return false
  if (l.adminOnly) return isAdmin()
  if (l.userAdmin) return canAdministerUsers()
  if (l.roleAny)   return isAdmin() || hasRole(...l.roleAny)
  return true
}).map(l => ({ ...l, label: t(l.label), desc: t(l.desc) })))
const flatLinks = visibleLinks

// Gruppierung wie in der NetBox-Doku: Gruppen mit Untereinträgen, einklappbar (Zustand bleibt im Browser erhalten)
const GROUPS = [
  { key: 'dash',   links: ['/dashboard'] },
  { key: 'infra',  label: 'Infrastruktur', links: ['/sites', '/ansprechpartner', '/racks', '/devices', '/catalog', '/vlans'] },
  { key: 'cabling', label: 'Verkabelung',  links: ['/cablelist', '/bundles', '/compare', '/timetravel'] },
  { key: 'plan',   label: 'Planung',       links: ['/reservations', '/workorders', '/capacity'] },
  { key: 'nets',   label: 'Netze',         links: ['/wan', '/telephony', '/energy', '/ot', '/building', '/security'] },
  { key: 'ops',    label: 'Betrieb',       links: ['/cleanup', '/inspections', '/contracts', '/reports', '/import', '/admin'] },
]
const tree = computed(() => GROUPS.map(g => {
  const links = g.links.map(to => visibleLinks.value.find(l => l.to === to)).filter(Boolean)
  if (!links.length) return null
  return g.label ? { key: g.key, label: t(g.label), children: links } : { key: g.key, link: links[0] }
}).filter(Boolean))

const route = useRoute()
const openGroups = ref(JSON.parse(localStorage.getItem('opp_nav_open') || '{}'))
const inGroup = (item) => (item.children || []).some(l => route.path === l.to || route.path.startsWith(l.to + '/'))
const hasActive = inGroup
// Die Gruppe der aktuellen Seite ist immer aufgeklappt, andere nach gespeichertem Zustand (Standard: offen)
const isOpen = (key) => {
  const item = tree.value.find(i => i.key === key)
  return (item && inGroup(item)) || openGroups.value[key] !== false
}
function toggleGroup(key) {
  openGroups.value = { ...openGroups.value, [key]: !isOpen(key) }
  localStorage.setItem('opp_nav_open', JSON.stringify(openGroups.value))
}

function toggleTheme() {
  isDark.value = !isDark.value
  localStorage.setItem('opp_theme', isDark.value ? 'dark' : 'light')
  window.dispatchEvent(new Event('storage'))
}

async function doLogout() {
  try { await api.logout() } catch {}
  clearToken()
  router.push('/login')
}

onMounted(() => { isDark.value = localStorage.getItem('opp_theme') === 'dark' })
</script>
