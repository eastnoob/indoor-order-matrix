"""Print the full IFC readiness list without running a package or opening Blender."""
import argparse
import json
from pathlib import Path
import sys

if __package__ and __package__.count(".") >= 3:
    from ....adapters.ifc_evidence_preflight import inspect_ifc
else:
    if not __package__:
        sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from adapters.ifc_evidence_preflight import inspect_ifc


def main(argv=None):
    """Return zero for ready, one for blocking findings, two for an incomplete inspection."""
    parser = argparse.ArgumentParser(description="检查当前 IFC 的全部证据包输入")
    parser.add_argument("source", type=Path)
    parser.add_argument("--intended-domain", type=Path, help="已确认的墙围区域清单")
    parser.add_argument("--grid-id", help="参照轴网 GlobalId")
    parser.add_argument("--support-id", help="支撑楼板 GlobalId")
    parser.add_argument("--spacing-m", type=float, default=0.5)
    parser.add_argument("--eye-height-m", type=float, default=1.5)
    parser.add_argument("--json", type=Path, help="完整明细的输出路径")
    parser.add_argument("--text", type=Path, help="分组清单的输出路径")
    args = vars(parser.parse_args(argv))
    json_path, text_path = args.pop("json"), args.pop("text")
    protected = {args["source"].resolve()}
    if area := args["intended_domain"]:
        protected.update((area.resolve(), area.resolve().with_name("confirmed_domain_result.json")))
    for target in (json_path, text_path):
        if target is not None:
            if target.resolve() in protected:
                parser.error("报告文件不能与输入文件或另一份报告同名")
            protected.add(target.resolve())
    report = inspect_ifc(**args).report
    text = report.to_text()
    print(text)
    for path, contents in ((text_path, text), (json_path, json.dumps(report.to_dict(), ensure_ascii=False, indent=2))):
        if path is not None:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(contents + "\n", encoding="utf-8")
            except OSError as error:
                parser.error(f"无法写入报告 {path}，{error}")
    return 2 if not report.complete else int(not report.can_run)


if __name__ == "__main__":
    raise SystemExit(main())
