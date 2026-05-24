"""
环境检查脚本（V1.1.1）

检查开发环境是否满足项目运行要求。
"""
import sys
import os
import platform
import subprocess
import warnings


def _run_cmd(cmd: list[str]) -> tuple[bool, str]:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        return result.returncode == 0, result.stdout.strip() or result.stderr.strip()
    except FileNotFoundError:
        return False, ""
    except subprocess.TimeoutExpired:
        return False, "timeout"


def check_python() -> bool:
    ok, ver = _run_cmd(["python", "--version"])
    if not ok:
        ok, ver = _run_cmd(["python3", "--version"])
    if not ok:
        print("[FAIL] Python 未安装或未加入 PATH")
        return False

    version_str = ver.replace("Python ", "").strip()
    parts = version_str.split(".")
    major = int(parts[0])
    minor = int(parts[1]) if len(parts) > 1 else 0

    if major >= 3 and minor >= 10:
        print(f"[ OK ] Python {version_str}")
        return True
    else:
        print(f"[WARN] Python {version_str} (< 3.10)，建议升级")
        return True


def check_pip() -> bool:
    ok, ver = _run_cmd(["python", "-m", "pip", "--version"])
    if not ok:
        ok, ver = _run_cmd(["pip", "--version"])
    if ok:
        print(f"[ OK ] pip: {ver[:60]}...")
        return True
    print("[FAIL] pip 不可用")
    return False


def check_node() -> bool:
    ok, ver = _run_cmd(["node", "--version"])
    if ok:
        print(f"[ OK ] Node {ver}")
        return True
    print("[WARN] Node 未安装，前端无法构建")
    return False


def check_npm() -> bool:
    ok, ver = _run_cmd(["npm", "--version"])
    if ok:
        print(f"[ OK ] npm {ver}")
        return True
    print("[WARN] npm 不可用")
    return False


def check_path_encoding() -> bool:
    cwd = os.getcwd()
    has_chinese = any('\u4e00' <= ch <= '\u9fff' or '\u3000' <= ch <= '\u303f' for ch in cwd)
    if has_chinese:
        print(f"[WARN] 当前路径含中文字符: {cwd}")
        print("       建议将项目移动到纯英文路径，如 C:\\projects\\cn-paper-agent")
        return True  # 只警告不退出
    print(f"[ OK ] 路径无特殊字符: {cwd}")
    return True


def check_backend_files() -> bool:
    backend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    required = ["main.py", "requirements.txt", "core/config.py", "core/models.py"]
    missing = []
    for fname in required:
        if not os.path.isfile(os.path.join(backend_dir, fname)):
            missing.append(fname)
    if missing:
        print(f"[FAIL] 后端缺少关键文件: {missing}")
        return False
    print(f"[ OK ] 后端关键文件完整 ({len(required)}个)")
    return True


def check_frontend_files() -> bool:
    frontend_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend"
    )
    required = ["package.json", "vite.config.ts", "index.html", "src/main.tsx", "src/App.tsx"]
    missing = []
    for fname in required:
        if not os.path.isfile(os.path.join(frontend_dir, fname)):
            missing.append(fname)
    if missing:
        print(f"[WARN] 前端缺少文件: {missing}")
        return False
    print(f"[ OK ] 前端关键文件完整 ({len(required)}个)")
    return True


def check_storage_writable() -> bool:
    storage_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "storage"
    )
    os.makedirs(storage_dir, exist_ok=True)
    test_file = os.path.join(storage_dir, ".write_test")
    try:
        with open(test_file, "w") as f:
            f.write("test")
        os.remove(test_file)
        print(f"[ OK ] storage 目录可写")
        return True
    except OSError as e:
        print(f"[FAIL] storage 目录不可写: {e}")
        return False


def main():
    print("=" * 50)
    print(" cn-paper-agent 环境检查")
    print("=" * 50)
    print()

    results = {
        "Python >= 3.10": check_python(),
        "pip": check_pip(),
        "Node": check_node(),
        "npm": check_npm(),
        "路径编码": check_path_encoding(),
        "后端文件": check_backend_files(),
        "前端文件": check_frontend_files(),
        "Storage 可写": check_storage_writable(),
    }

    print()
    print("=" * 50)
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    print(f" 结果: {passed}/{total} 项通过")
    if passed < total:
        print(f" 请根据上述提示修复后再运行测试。")
    else:
        print(f" 环境检查全部通过，可以运行测试。")
    print("=" * 50)

    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())