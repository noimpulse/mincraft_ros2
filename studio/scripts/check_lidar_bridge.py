"""Check the decoder loaded from the sourced ROS workspace before starting the bridge."""
import base64
import sys


def main():
    try:
        from minecraft_robot_bridge.imaging import decode
    except ImportError as error:
        print(f'ROS-пакет моста недоступен: {error}. Нажмите «Обновить мост».')
        return 1
    sample = bytes(8192 * 12)
    try:
        ready = decode('xyz', base64.b64encode(sample).decode('ascii')) == sample
    except ValueError:
        ready = False
    if not ready:
        print(f'Декодер {decode.__code__.co_filename} не принимает кадр лидара 2.4 '
              '(8192 точки). Нажмите «Обновить мост», дождитесь Workspace ready. '
              'и снова нажмите «Запустить мост».')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
