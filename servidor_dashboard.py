"""
Servidor HTTP local para el dashboard IBKR.
Sirve archivos estáticos desde la carpeta del proyecto en localhost:8000.
"""

import http.server
import socketserver
import os
import webbrowser
import sys

PORT = 8000
DIRECTORY = os.path.dirname(os.path.abspath(__file__))


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def end_headers(self):
        # Permitir refresco sin caché para que los cambios en JSON se vean al instante
        self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate')
        self.send_header('Pragma', 'no-cache')
        self.send_header('Expires', '0')
        super().end_headers()

    def log_message(self, format, *args):
        # Log más limpio en consola
        print(f"  → {self.address_string()} - {format % args}")


def main():
    print("=" * 60)
    print("IBKR DASHBOARD - SERVIDOR LOCAL")
    print("=" * 60)
    print(f"Directorio servido: {DIRECTORY}")
    print(f"URL del dashboard:  http://localhost:{PORT}/dashboard.html")
    print("=" * 60)
    print("Presiona Ctrl+C para detener el servidor.\n")

    try:
        with socketserver.TCPServer(("", PORT), Handler) as httpd:
            # Abrir navegador automáticamente
            webbrowser.open(f"http://localhost:{PORT}/dashboard.html")
            httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n\nServidor detenido por el usuario.")
        sys.exit(0)
    except OSError as e:
        if e.errno == 10048:  # Puerto ocupado en Windows
            print(f"\n⚠ Puerto {PORT} ya está en uso. Cierra otras instancias o usa otro puerto.")
        else:
            raise


if __name__ == "__main__":
    main()