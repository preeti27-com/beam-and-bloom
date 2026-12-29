"""Beam & Bloom - start the café with:  python main.py"""
import sys


def main():
    try:
        from app.ui.shell import App
    except ModuleNotFoundError as error:
        sys.exit(f"Missing package: {error.name}\nInstall everything with:  python -m pip install -r requirements.txt")
    App().mainloop()


if __name__ == "__main__":
    main()
