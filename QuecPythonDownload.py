import sys
import os
from utils import *
from qpy import QuecPyDownload


def wait_for_key():
    if not sys.stdin.isatty():
        return
    print("Download finished. Press any key to exit...", flush=True)
    if os.name == 'nt':
        import msvcrt
        # Discard keys entered while the download tool was running.
        while msvcrt.kbhit():
            msvcrt.getwch()
        msvcrt.getwch()
    else:
        input()


def main():
    import argparse
    cmd_parser = argparse.ArgumentParser(description="Download firmware on the QuecPython.")
    cmd_parser.add_argument(
        "-l",
        "--log",
        action="store_true",
        default=False,
        help="Enable logging",
    )
    cmd_parser.add_argument(
        "-d",
        "--device",
        help="serial device; auto-detect Quectel USB AT Port or Quectel Download Port when omitted",
    )
    cmd_parser.add_argument(
        "-b",
        "--baudrate",
        default=os.environ.get("QUECPYTHON_BAUDRATE", "115200"),
        help="the baud rate of the serial device",
    )
    cmd_parser.add_argument(
        "-f", 
        "--file", 
        help="input QuecPython firmware file",
        nargs='+'  # for file names with space
    )
    cmd_parser.add_argument("--no-pause", action="store_true", help="Exit immediately after download (GUI worker mode)")
    args = cmd_parser.parse_args()

    app_config['log'] = args.log
    # open the connection to the qpyoard
    try:
        QuecPythonOutput("SYS PATH: " + str(EXE_ABSOLUTE_PATH))
        if args.file is None:
            print("Please input the firmware file with -f")
            sys.exit(1)
        else:
            if args.device is None:
                args.device = find_quectel_port()
                QuecPythonOutput('Progress : detected Quectel port ' + args.device)
            args.file = ' '.join(args.file)  # for file names with space
            print(args.device, args.baudrate, args.file)
            qpy = QuecPyDownload(args.device, args.baudrate, args.file)
            if not args.no_pause:
                wait_for_key()
    except QuecPyDownloadError as err:
        print('Error: {}'.format(err), file=sys.stderr, flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
