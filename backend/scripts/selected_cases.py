import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from importlib import import_module

import_aws = import_module("scripts.import_aws")

case_ids = [
    "774c7a547228c5dd5c1e1cf6",
    "2aa3aebd392aeee6fb18d096",
    "2e7fcf596b607d8bcb64b866",
    "a23009713b1fac8157f792b7",
    "07a15250ea11f88c70a904ee",
]

for case_id in case_ids:
    print("\nImporting:", case_id)

    sys.argv = [
        "import_aws",
        "--year", "2023",
        "--domain", "criminal",
        "--index-id", case_id,
    ]

    import_aws.main()