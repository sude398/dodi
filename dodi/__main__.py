"""python -m dodi  →  Dodi'yi başlatır."""
import signal


def main():
    from dodi import gunluk, rag
    gunluk.kur(rag.DATA_DIR)
    from dodi.arayuz.uygulama import DodiApp
    signal.signal(signal.SIGINT, signal.SIG_DFL)      # terminalde Ctrl+C ile kapanabilsin
    DodiApp().mainloop()


if __name__ == "__main__":
    main()
