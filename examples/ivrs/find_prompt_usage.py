"""Find exact, case-sensitive named prompt references across all domain IVRs.

Run from the repository root with the virtual environment activated:
    python examples/ivrs/find_prompt_usage.py --username YOUR_USERNAME \
        --prompt-name "Bradesco Bank"

The password is prompted securely. This is read-only and writes only matching
prompt references to a private CSV, never raw IVR XML.
"""

import logging
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

from requests.exceptions import RequestException
from zeep.exceptions import Fault, TransportError

from five9.five9_session import Five9ClientCreationError
from five9.utils.common import common_parser_arguments, create_five9_client
from five9.utils.ivr_prompt_inventory import inventory_rows, write_inventory


def main():
    args = common_parser_arguments(
        additional_args=[
            {
                "name": "--prompt-name",
                "required": True,
                "help": "Exact, case-sensitive domain prompt name",
            },
            {
                "name": "--output",
                "default": "private/prompt_usage_{}.csv".format(
                    datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                ),
                "help": "New local CSV path (default: timestamped file in private/)",
            },
        ]
    )
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
    )
    try:
        if not args.prompt_name.strip():
            raise ValueError("Prompt name must not be blank")
        if Path(args.output).exists():
            raise FileExistsError("Output already exists; choose a new --output path")
        client = create_five9_client(args)
        logging.info("Retrieving all IVRs (read-only)")
        ivrs = client.throttled_service.getIVRScripts(namePattern=".*")
        if ivrs is None:
            raise ValueError("getIVRScripts returned no response; search incomplete")
        rows = [
            row
            for row in inventory_rows(
                client.domain_name, [], ivrs, file_prompts_only=True
            )
            if row["Prompt name"] == args.prompt_name
        ]
        write_inventory(args.output, rows)
        for row in rows:
            logging.info(
                "IVR: %s | Module: %s (%s)",
                row["IVR script"],
                row["Module name"],
                row["Module type"],
            )
        logging.info(
            "Scanned %d IVRs: %d references in %d IVRs. Report: %s",
            len(ivrs),
            len(rows),
            len({row["IVR script"] for row in rows}),
            args.output,
        )
        logging.info(
            "Direct named references only; dynamically selected prompts are not resolved."
        )
        return 0
    except (
        Five9ClientCreationError,
        RequestException,
        Fault,
        TransportError,
        OSError,
        ValueError,
        ET.ParseError,
    ) as exc:
        logging.error("Prompt search failed (%s): %s", type(exc).__name__, exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
