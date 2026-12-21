"""Takvim sekmesi: ay görünümü, günün etkinlikleri, ekleme/düzenleme/silme."""
import calendar
import logging
import threading

from googleapiclient.discovery import build
import customtkinter as ctk

from dodi.araclar.takvim import authenticate_google_calendar, create_event, delete_event, get_events_on_date
from dodi.arayuz.tema import (ACCENT_COLOR, ACCENT_HOVER, ACCENT_YAZI, BORDER, SECILI, SOLUK_YAZI,
                              TAB_BG_INACTIVE, TEHLIKE, TEHLIKE_SOFT,
                              TEXT_COLOR, TEXT_LIGHT, WHITE_CARD)

log = logging.getLogger(__name__)


class TakvimMixin:
    def init_calendar_ui(self):
        self.calendar_frame = ctk.CTkFrame(self.content_container, fg_color="transparent")
        self.cal_container = ctk.CTkFrame(self.calendar_frame, fg_color="transparent", corner_radius=15)
        self.cal_container.pack(fill="x", pady=(0, 15))

        self.cal_header = ctk.CTkFrame(self.cal_container, fg_color="transparent")
        self.cal_header.pack(fill="x", padx=15, pady=(5, 10))
        self.month_year_label = ctk.CTkLabel(self.cal_header, text="", font=("Arial", 16, "bold"), text_color=TEXT_COLOR)
        self.month_year_label.pack(side="left")
        
        nav_frame = ctk.CTkFrame(self.cal_header, fg_color="transparent")
        nav_frame.pack(side="right")
        ctk.CTkButton(nav_frame, text="<", font=("Arial", 16, "bold"), text_color=TEXT_COLOR, fg_color="transparent", hover_color=TAB_BG_INACTIVE, width=30, height=30, corner_radius=15, command=lambda: self.change_month(-1)).pack(side="left", padx=2)
        ctk.CTkButton(nav_frame, text=">", font=("Arial", 16, "bold"), text_color=TEXT_COLOR, fg_color="transparent", hover_color=TAB_BG_INACTIVE, width=30, height=30, corner_radius=15, command=lambda: self.change_month(1)).pack(side="left", padx=2)

        self.days_frame = ctk.CTkFrame(self.cal_container, fg_color="transparent")
        self.days_frame.pack(fill="x", padx=10)
        for col, day in enumerate(["P", "P", "S", "Ç", "P", "C", "C"]):
            lbl = ctk.CTkLabel(self.days_frame, text=day, font=("Arial", 12, "bold"), text_color=TEXT_LIGHT)
            lbl.grid(row=0, column=col, sticky="nsew", pady=(0, 5))
            self.days_frame.columnconfigure(col, weight=1)

        self.dates_frame = ctk.CTkFrame(self.cal_container, fg_color="transparent")
        self.dates_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        add_frame = ctk.CTkFrame(self.calendar_frame, fg_color=TAB_BG_INACTIVE, corner_radius=10, height=45)
        add_frame.pack(fill="x", pady=(0, 10))
        self.event_entry = ctk.CTkEntry(add_frame, placeholder_text="Seçili güne etkinlik yaz...", border_width=0, fg_color="transparent", text_color=TEXT_COLOR)
        self.event_entry.pack(side="left", expand=True, fill="x", padx=10)
        self.event_entry.bind('<Return>', lambda e: self.add_calendar_event())
        ctk.CTkButton(add_frame, text="+", width=35, height=35, fg_color=ACCENT_COLOR, text_color=ACCENT_YAZI, corner_radius=8, command=self.add_calendar_event).pack(side="right", padx=5, pady=5)
        
        self.events_scroll = ctk.CTkScrollableFrame(self.calendar_frame, fg_color="transparent")
        self.events_scroll.pack(expand=True, fill="both")
        
        self.render_calendar()
        self.update_events_list()

    def change_month(self, delta):
        self.cal_month += delta
        if self.cal_month > 12: self.cal_month = 1; self.cal_year += 1
        elif self.cal_month < 1: self.cal_month = 12; self.cal_year -= 1
        self.after(10, self.render_calendar)

    def select_date(self, date_obj):
        self.selected_date = date_obj
        if (date_obj.year, date_obj.month) != (self.cal_year, self.cal_month):
            self.cal_month = date_obj.month
            self.cal_year = date_obj.year
        self.after(10, self.render_calendar)
        self.after(10, self.update_events_list)

    def render_calendar(self):
        aylar = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
        self.month_year_label.configure(text=f"{aylar[self.cal_month]} {self.cal_year}")
        for widget in self.dates_frame.winfo_children(): widget.destroy()

        cal = calendar.Calendar(firstweekday=6) 
        month_dates = cal.monthdatescalendar(self.cal_year, self.cal_month)

        for row, week in enumerate(month_dates):
            for col, date_obj in enumerate(week):
                day_str = str(date_obj.day)
                is_today = (date_obj == self.now.date())
                is_selected = (date_obj == self.selected_date)
                txt_color = TEXT_COLOR if date_obj.month == self.cal_month else SOLUK_YAZI
                bg_color = "transparent"
                hover_c = TAB_BG_INACTIVE 

                if is_selected: bg_color = SECILI; txt_color = TEXT_COLOR
                if is_today: bg_color = ACCENT_COLOR; txt_color = ACCENT_YAZI; hover_c = ACCENT_HOVER

                btn = ctk.CTkButton(self.dates_frame, text=day_str, font=("Arial", 11, "bold" if is_today or is_selected else "normal"), text_color=txt_color, fg_color=bg_color, hover_color=hover_c, width=32, height=32, corner_radius=16, command=lambda d=date_obj: self.select_date(d))
                btn.grid(row=row, column=col, padx=2, pady=2, sticky="nsew")
                self.dates_frame.columnconfigure(col, weight=1)

    def update_events_list(self):
        for widget in self.events_scroll.winfo_children(): widget.destroy()
        aylar = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
        d = self.selected_date
        formatted_date = f"{d.day} {aylar[d.month]} {d.year}"
        date_str = self.selected_date.strftime("%Y-%m-%d")
        
        loading_lbl = ctk.CTkLabel(self.events_scroll, text="⏳ Google Takvim güncelleniyor...", font=("Arial", 11, "italic"), text_color=TEXT_LIGHT, anchor="w")
        loading_lbl.pack(fill="x", pady=5)

        def fetch():
            try:
                events = get_events_on_date.invoke({"tarih": date_str})
                self.after(0, lambda: self._render_fetched_events(events, formatted_date))
            except Exception as e:
                self.after(0, lambda msg=str(e): loading_lbl.configure(text=f"Bağlantı hatası: {msg}", text_color=TEHLIKE))

        threading.Thread(target=fetch).start()

    def _render_fetched_events(self, events, formatted_date):
        for widget in self.events_scroll.winfo_children(): widget.destroy()
        ctk.CTkLabel(self.events_scroll, text=f"📅 {formatted_date} Programı", font=("Arial", 12, "bold"), text_color=TEXT_COLOR, anchor="w").pack(fill="x", pady=(0,5))

        if not events:
            ctk.CTkLabel(self.events_scroll, text="Bu tarihte bir etkinlik bulunmuyor.", text_color=TEXT_LIGHT, font=("Arial", 11, "italic"), anchor="w").pack(fill="x", pady=10)
        else:
            for ev in events:
                tarih_str = ev.get('tarih', '')
                saat = tarih_str.split("T")[1][:5] if "T" in tarih_str else "Tüm Gün"
                self.create_event_card(self.events_scroll, ev.get('etkinlik', 'İsimsiz'), saat, ev.get('id'))

    def add_calendar_event(self):
        text = self.event_entry.get().strip()
        if text:
            date_str = self.selected_date.strftime("%Y-%m-%d")
            start_time = f"{date_str}T09:00:00"
            end_time = f"{date_str}T10:00:00"
            self.event_entry.delete(0, 'end')
            
            def run_add():
                try:
                    create_event.invoke({"summary": text, "start_time": start_time, "end_time": end_time})
                    self.after(300, self.update_events_list)
                except Exception as e: log.warning(f"Hata: {e}")
            threading.Thread(target=run_add).start()

    def delete_calendar_event(self, event_id, card_widget):
        if not event_id: return
        def run_delete():
            try:
                delete_event.invoke({"event_id": event_id})
                self.after(0, self.update_events_list)
            except Exception as e: log.warning(f"Silme hatası: {e}")
        threading.Thread(target=run_delete).start()

    def edit_calendar_event(self, event_id, current_title, current_time_str):
        if not event_id: return
        
        edit_win = ctk.CTkToplevel(self)
        edit_win.title("Etkinliği Düzenle")
        edit_win.geometry("320x300")
        edit_win.attributes("-topmost", True)
        edit_win.configure(fg_color=WHITE_CARD)
        edit_win.geometry(f"+{self.winfo_x() + 50}+{self.winfo_y() + 50}")
        edit_win.transient(self)
        edit_win.grab_set()
        
        ctk.CTkLabel(edit_win, text="Etkinlik Adı:", font=("Arial", 12, "bold"), text_color=TEXT_COLOR).pack(pady=(15, 0), padx=20, anchor="w")
        title_entry = ctk.CTkEntry(edit_win, width=280, fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, border_width=0)
        title_entry.insert(0, current_title)
        title_entry.pack(pady=5, padx=20)
        
        ctk.CTkLabel(edit_win, text="Başlangıç Saati (Örn: 09:00):", font=("Arial", 12, "bold"), text_color=TEXT_COLOR).pack(pady=(10, 0), padx=20, anchor="w")
        start_entry = ctk.CTkEntry(edit_win, width=280, fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, border_width=0)
        start_entry.insert(0, current_time_str if current_time_str != "Tüm Gün" else "09:00")
        start_entry.pack(pady=5, padx=20)
        
        ctk.CTkLabel(edit_win, text="Bitiş Saati (Örn: 10:00):", font=("Arial", 12, "bold"), text_color=TEXT_COLOR).pack(pady=(10, 0), padx=20, anchor="w")
        end_entry = ctk.CTkEntry(edit_win, width=280, fg_color=TAB_BG_INACTIVE, text_color=TEXT_COLOR, border_width=0)
        try:
            h, m = map(int, start_entry.get().split(":"))
            end_entry.insert(0, f"{(h+1)%24:02d}:{m:02d}")
        except:
            end_entry.insert(0, "10:00")
        end_entry.pack(pady=5, padx=20)

        def save_changes():
            new_title = title_entry.get().strip()
            new_start = start_entry.get().strip()
            new_end = end_entry.get().strip()
            edit_win.destroy()
            
            def run_edit():
                try:
                    creds = authenticate_google_calendar()
                    service = build('calendar', 'v3', credentials=creds)
                    event = service.events().get(calendarId='primary', eventId=event_id).execute()
                    event['summary'] = new_title
                    date_str = self.selected_date.strftime("%Y-%m-%d")
                    if new_start and ":" in new_start:
                        event['start'] = {"dateTime": f"{date_str}T{new_start}:00", "timeZone": "Europe/Istanbul"}
                    if new_end and ":" in new_end:
                        event['end'] = {"dateTime": f"{date_str}T{new_end}:00", "timeZone": "Europe/Istanbul"}
                    service.events().update(calendarId='primary', eventId=event_id, body=event).execute()
                    self.after(300, self.update_events_list)
                except Exception as e: 
                    log.warning(f"Düzenleme hatası: {e}")
                    
            threading.Thread(target=run_edit).start()

        ctk.CTkButton(edit_win, text="Değişiklikleri Kaydet", fg_color=ACCENT_COLOR, hover_color=ACCENT_HOVER, text_color=ACCENT_YAZI, command=save_changes).pack(pady=20)

    def create_event_card(self, parent, title, time_str, event_id):
        card = ctk.CTkFrame(parent, fg_color=WHITE_CARD, border_color=BORDER, border_width=1, corner_radius=10)
        card.pack(fill="x", pady=(0, 6))
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=12, pady=10)
        
        ctk.CTkLabel(inner, text="📌", font=("Arial", 14)).pack(side="left", padx=(0, 8))
        text_frame = ctk.CTkFrame(inner, fg_color="transparent")
        text_frame.pack(side="left", fill="both", expand=True)
        ctk.CTkLabel(text_frame, text=title, font=("Arial", 13, "bold"), text_color=TEXT_COLOR, anchor="w").pack(fill="x")
        ctk.CTkLabel(text_frame, text=f"🕒 {time_str}", font=("Arial", 11), text_color=TEXT_LIGHT, anchor="w").pack(fill="x")
        
        actions_frame = ctk.CTkFrame(inner, fg_color="transparent")
        actions_frame.pack(side="right", padx=(5, 0))
        
        edit_btn = ctk.CTkButton(
            actions_frame, text="✎", font=("Arial", 16), text_color=TEXT_LIGHT, 
            fg_color="transparent", hover_color=TAB_BG_INACTIVE, 
            width=30, height=30, corner_radius=15, cursor="hand2",
            command=lambda eid=event_id, t=title, ts=time_str: self.edit_calendar_event(eid, t, ts)
        )
        edit_btn.pack(side="left", padx=4)
        
        delete_btn = ctk.CTkButton(
            actions_frame, text="✕", font=("Arial", 16), text_color=TEXT_LIGHT, 
            fg_color="transparent", hover_color=TEHLIKE_SOFT,
            width=30, height=30, corner_radius=15, cursor="hand2",
            command=lambda eid=event_id, c=card: self.delete_calendar_event(eid, c)
        )
        delete_btn.pack(side="left", padx=4)
