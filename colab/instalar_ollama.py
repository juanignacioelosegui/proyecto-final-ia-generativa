"""Instalación para Colab con dependencias y salida de error visible."""
import os
import platform
import shutil
import subprocess
from pathlib import Path


def ejecutar_con_registro(command, log_path):
    """Conservar y mostrar stdout y stderr. No ejecutar comandos como cadenas."""
    with Path(log_path).open('w', encoding='utf-8') as log:
        log.write('COMANDO: ' + repr(command) + '\n')
        log.flush()
        process = subprocess.Popen(command, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in process.stdout:
            print(line, end='', flush=True)
            log.write(line)
        result = process.wait()
    if result:
        raise RuntimeError(
            f'Falló {command[0]} con código {result}. '
            f'La salida completa está arriba y en {log_path}'
        )


def instalar_ollama(log_dir):
    if platform.system() != 'Linux' or not Path('/content').exists():
        raise RuntimeError('Esta instalación debe ejecutarse en Google Colab')
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    missing = [tool for tool in ('curl', 'zstd') if not shutil.which(tool)]
    if missing:
        print('Instalando dependencias:', ', '.join(missing))
        if not shutil.which('apt-get'):
            raise RuntimeError('No se encuentra apt-get para instalar ' + ', '.join(missing))
        prefix = [] if os.geteuid() == 0 else ['sudo', '-n']
        ejecutar_con_registro(prefix + ['apt-get', 'update'], log_dir / 'apt_update.log')
        ejecutar_con_registro(prefix + ['apt-get', 'install', '-y', *missing],
                              log_dir / 'apt_install.log')
        still_missing = [tool for tool in missing if not shutil.which(tool)]
        if still_missing:
            raise RuntimeError('Siguen faltando dependencias: ' + ', '.join(still_missing))

    # Descargar y ejecutar por separado evita ocultar fallos en una tubería.
    script_path = log_dir / 'ollama_install.sh'
    ejecutar_con_registro([
        'curl', '--fail', '--show-error', '--location', '--retry', '3',
        '--connect-timeout', '30', '--max-time', '180',
        'https://ollama.com/install.sh', '--output', str(script_path),
    ], log_dir / 'descarga_instalador.log')
    if not script_path.is_file() or script_path.stat().st_size == 0:
        raise RuntimeError('La descarga del instalador está vacía')
    ejecutar_con_registro(['bash', str(script_path)], log_dir / 'instalacion_ollama.log')
    if not shutil.which('ollama'):
        raise RuntimeError('El instalador terminó pero ollama no está en PATH')
    print('Ollama instalado. Continuar con el inicio del servidor y la carga del modelo.')


if __name__ == '__main__':
    instalar_ollama('/content/factibilidad_comidas/instalacion')
