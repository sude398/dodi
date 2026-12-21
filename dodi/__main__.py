"""python -m dodi  →  Dodi'yi başlatır."""
import os
import signal


def main():
    from dodi import gunluk, rag
    gunluk.kur(rag.DATA_DIR)
    from dodi.arayuz.uygulama import DodiApp
    signal.signal(signal.SIGINT, signal.SIG_DFL)      # terminalde Ctrl+C ile kapanabilsin
    DodiApp().mainloop()
    os._exit(0)                                       # ✕ sonrası arka plan iş parçacıkları beklenmez


if __name__ == "__main__":
    main()
