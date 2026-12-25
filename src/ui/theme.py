"""Tema dan transisi antarhalaman."""

from pathlib import Path

import streamlit as st


def apply() -> None:
    st.html(Path(__file__).with_name("orbit.css"))
    page_effects = st.components.v2.component("orbit_effects", js=PAGE_EFFECTS)
    page_effects(key="orbit_effects", data=st.session_state.page)


# Streamlit belum menyediakan pengaturan bahasa untuk kalender rentang.
PAGE_EFFECTS = """
    export default function({data: page}) {
      const main = document.querySelector('[data-testid="stMain"]');
      if (main && main.dataset.orbitPage !== page) {
        main.dataset.orbitPage = page;
        main.scrollTo({top:0});
      }
      const labels = new Map(Object.entries({
        Su:"Min", Mo:"Sen", Tu:"Sel", We:"Rab", Th:"Kam", Fr:"Jum", Sa:"Sab",
        "Choose a date range":"Pilih rentang tanggal", None:"Tanpa pilihan",
        "Past Week":"Seminggu terakhir", "Past Month":"Sebulan terakhir",
        "Past 3 Months":"3 bulan terakhir", "Past 6 Months":"6 bulan terakhir",
        "Past Year":"Setahun terakhir", "Past 2 Years":"2 tahun terakhir",
        "Press the down arrow key to interact with the calendar and select a date. Press the escape button to close the calendar.":
          "Tekan panah bawah untuk memilih tanggal. Tekan Escape untuk menutup kalender."
      }));
      for (let m=0; m<12; m++) {
        const month = new Date(2020,m,1);
        labels.set(month.toLocaleString("en",{month:"long"}),month.toLocaleString("id",{month:"long"}));
      }
      function translate(root) {
        const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
        while (walker.nextNode()) {
          const node = walker.currentNode, original = node.data.trim();
          const value = labels.get(original) || original.replace(
            /^Selected date range is from (.+) to (.+)[.]$/, "Rentang terpilih dari $1 sampai $2.");
          if (value !== original) node.data = value;
        }
      }
      function localize() {
        const field = document.querySelector(".st-key-date_range");
        if (!field) return;
        translate(field);
        const calendar = document.querySelector('[data-baseweb="calendar"]');
        if (!calendar) return;
        translate(calendar);
        document.querySelectorAll('[data-baseweb="popover"] [role="listbox"]').forEach(translate);
      }
      const observer = new MutationObserver(localize);
      observer.observe(document.body, {childList:true, subtree:true, characterData:true});
      localize();
      return () => observer.disconnect();
    }
"""
