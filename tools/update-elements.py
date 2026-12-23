"""Writes src/elements.blood from the npm package mutation-testing-elements.

    npm pack mutation-testing-elements@3.9.0
    tar xf mutation-testing-elements-3.9.0.tgz
    python3 tools/update-elements.py package

Update the version in third_party/NOTICE.md, and the licence if it changed.
"""

import json
import pathlib
import sys

package = pathlib.Path(sys.argv[1])
version = json.loads((package / "package.json").read_text("utf8"))["version"]
script = (package / "dist/mutation-test-elements.js").read_text("utf8")

# Neither of these may appear inside a <script> element.
script = script.replace("</script", "<\\/script").replace("<!--", "<\\!--")
if '"####' in script:
    sys.exit("the script contains the end of the Blood string: use more #")

out = pathlib.Path(__file__).parent.parent / "src/elements.blood"
out.write_text(
    f"""/// The script of the HTML report: mutation-testing-elements {version}.
///
/// Copyright its authors, Apache License 2.0: see third_party/NOTICE.md.
/// `tools/update-elements.py` writes this file.
namespace pathogen

const ELEMENTS: str = r####"{script}"####
""",
    "utf8",
)
