# -*- coding: utf-8 -*-
"""Maya/Qt에 의존하지 않는 제출 전 검증과 파일 복사."""

import os
import hashlib
import shutil
import ntpath
import re
from datetime import datetime


SCENE_EXTENSIONS = (".ma", ".mb")
RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL"}
RESERVED_NAMES.update("COM{}".format(i) for i in range(1, 10))
RESERVED_NAMES.update("LPT{}".format(i) for i in range(1, 10))


def parse_exclusions(text):
    """쉼표로 구분한 이름 부분 문자열. 대소문자를 구분하지 않는다."""
    return tuple(dict.fromkeys(
        part.strip().casefold() for part in (text or "").split(",") if part.strip()
    ))


def _excluded_name(name, patterns):
    folded = name.casefold()
    return any(pattern in folded for pattern in patterns)


def _excluded_path(path, source_dir, patterns):
    relative = os.path.relpath(path, source_dir)
    if relative == ".":
        return False
    return any(_excluded_name(part, patterns) for part in relative.split(os.sep))


def _same_path(left, right):
    return os.path.normcase(os.path.realpath(left)) == os.path.normcase(os.path.realpath(right))


def _within(path, directory):
    try:
        path = os.path.normcase(os.path.realpath(path))
        directory = os.path.normcase(os.path.realpath(directory))
        return os.path.commonpath((path, directory)) == directory
    except ValueError:
        return False


def latest_scene_file(scene_directory):
    """작업 폴더의 최신 씬. 최근 수정 파일 계열에 더 높은 vNN이 있으면 그 파일."""
    scenes = _scene_files(scene_directory)
    if not scenes:
        return None
    try:
        most_recent = max(scenes, key=lambda path: (os.path.getmtime(path), path.lower()))
        family, _ = _version_info(most_recent)
        peers = [path for path in scenes if _version_info(path)[0] == family]
        return max(peers, key=_version_sort_key)
    except OSError:
        return None


def _scene_files(scene_directory):
    if not scene_directory or not os.path.isdir(scene_directory):
        return []
    scenes = []
    try:
        for name in os.listdir(scene_directory):
            if name.lower().endswith(SCENE_EXTENSIONS):
                path = os.path.join(scene_directory, name)
                if os.path.isfile(path):
                    scenes.append(path)
    except OSError:
        return []
    return scenes


def _version_info(path):
    stem = os.path.splitext(os.path.basename(path))[0]
    match = re.search(r"(?i)(?:^|[_\-.])v(\d+)(?=$|[_\-.])", stem)
    if match:
        family = (stem[:match.start()] + stem[match.end():]).strip("_-.").lower()
        return family, int(match.group(1))
    return stem.lower(), None


def _version_sort_key(path):
    _, version = _version_info(path)
    return (version if version is not None else -1, os.path.getmtime(path), path.lower())


def latest_version_peer(path, scene_directory):
    """같은 파일명 계열에서 vNN과 수정 시간을 비교한 최신 파일."""
    family, _ = _version_info(path)
    peers = [candidate for candidate in _scene_files(scene_directory)
             if _version_info(candidate)[0] == family]
    if not peers:
        return None
    try:
        return max(peers, key=_version_sort_key)
    except OSError:
        return None


def resolve_submission_dir(base_dir, folder_template="", scene_path="", date_text=None):
    """기존 제출 폴더 아래의 상대 경로를 확정한다. 이 함수는 폴더를 만들지 않는다."""
    if not base_dir:
        raise ValueError(u"제출 폴더를 선택하세요.")
    if not os.path.isabs(base_dir):
        raise ValueError(u"제출 폴더는 절대 경로로 지정하세요.")
    base = os.path.abspath(base_dir)
    text = (folder_template or "").strip()
    if not text:
        return base

    replacements = {
        "date": date_text or datetime.now().strftime("%Y%m%d"),
        "scene": os.path.splitext(os.path.basename(scene_path))[0],
    }
    for token in re.findall(r"\{([^{}]+)\}", text):
        if token not in replacements:
            raise ValueError(u"사용할 수 없는 폴더 변수입니다: {{{}}}".format(token))
        if not replacements[token]:
            raise ValueError(u"작업 폴더의 최신 씬 이름이 없어 {scene} 변수를 사용할 수 없습니다.")
        text = text.replace("{" + token + "}", replacements[token])
    if "{" in text or "}" in text:
        raise ValueError(u"폴더 변수의 중괄호를 확인하세요.")

    text = text.replace("\\", "/")
    if text.startswith("/") or ntpath.splitdrive(text)[0]:
        raise ValueError(u"추가 폴더는 제출 폴더 아래의 상대 경로만 입력하세요.")
    parts = [part.strip() for part in text.split("/")]
    if any(not part or part in (".", "..") for part in parts):
        raise ValueError(u"추가 폴더에 빈 이름이나 . 또는 ..을 사용할 수 없습니다.")
    for part in parts:
        if (
            any(character in part for character in '<>:"|?*')
            or any(ord(character) < 32 for character in part)
            or part.endswith(".")
        ):
            raise ValueError(u"폴더 이름에 사용할 수 없는 문자가 있습니다: {}".format(part))
        if part.split(".")[0].upper() in RESERVED_NAMES:
            raise ValueError(u"Windows 예약 이름은 폴더로 사용할 수 없습니다: {}".format(part))

    final_dir = os.path.join(base, *parts)
    if not _within(final_dir, base):
        raise ValueError(u"추가 폴더가 제출 폴더 밖으로 벗어났습니다.")
    current = base
    for part in parts:
        current = os.path.join(current, part)
        if os.path.lexists(current) and not os.path.isdir(current):
            raise ValueError(u"폴더를 만들 위치에 파일이 있습니다: {}".format(current))
    return final_dir


def _expand_selected_items(selected_paths, source_dir, destination_dir, issues, exclusions=()):
    """선택 폴더를 하위 파일과 빈 폴더까지 펼친다."""
    files = []
    directories = []
    seen = set()

    def add(path, is_directory):
        key = os.path.normcase(os.path.abspath(path))
        if key not in seen:
            seen.add(key)
            (directories if is_directory else files).append(path)

    for selected in selected_paths:
        source = os.path.abspath(selected)
        if os.path.islink(source):
            issues.append(u"바로 가기/심볼릭 링크는 제출할 수 없습니다: {}".format(source))
            continue
        if not os.path.exists(source):
            issues.append(u"선택한 항목이 없습니다: {}".format(source))
            continue
        if not source_dir or not _within(source, source_dir):
            issues.append(u"작업 폴더 밖의 항목은 제출할 수 없습니다: {}".format(source))
            continue
        if _excluded_path(source, source_dir, exclusions):
            issues.append(u"선택 항목이 검색 제외 규칙에 걸립니다: {}".format(source))
            continue
        if destination_dir and _within(source, destination_dir):
            issues.append(u"제출 폴더 안의 항목은 다시 제출할 수 없습니다: {}".format(source))
            continue
        if os.path.isfile(source):
            add(source, False)
            continue
        if not os.path.isdir(source):
            issues.append(u"제출할 수 없는 항목입니다: {}".format(source))
            continue
        if destination_dir and _within(destination_dir, source):
            issues.append(u"선택 폴더 안에 제출 폴더가 있습니다: {}".format(source))
            continue

        def on_walk_error(error):
            issues.append(u"폴더를 읽을 수 없습니다: {}".format(error))

        for root, child_dirs, names in os.walk(source, onerror=on_walk_error):
            if not os.access(root, os.R_OK):
                issues.append(u"폴더를 읽을 수 없습니다: {}".format(root))
            add(root, True)
            child_dirs.sort()
            names.sort()
            for child in list(child_dirs):
                child_path = os.path.join(root, child)
                if _excluded_name(child, exclusions):
                    child_dirs.remove(child)
                elif os.path.islink(child_path):
                    issues.append(u"폴더 안의 심볼릭 링크는 제출할 수 없습니다: {}".format(child_path))
                    child_dirs.remove(child)
            for name in names:
                if _excluded_name(name, exclusions):
                    continue
                path = os.path.join(root, name)
                if os.path.islink(path):
                    issues.append(u"폴더 안의 심볼릭 링크는 제출할 수 없습니다: {}".format(path))
                elif os.path.isfile(path):
                    add(path, False)
                else:
                    issues.append(u"폴더 안의 항목을 읽을 수 없습니다: {}".format(path))
    return directories, files


def validate_submission(
    scene_path, scene_modified, selected_paths, destination_dir,
    source_dir=None, folder_template="", exclusions=""
):
    """(복사 계획, 차단 사유, 경고)를 반환한다. 경고는 최종 확인창에 표시한다."""
    issues = []
    warnings = []
    plan = []
    scene_path = os.path.abspath(scene_path) if scene_path else ""
    source_dir = source_dir if source_dir is not None else (os.path.dirname(scene_path) if scene_path else "")
    if source_dir and not os.path.isabs(source_dir):
        issues.append(u"작업 폴더는 절대 경로로 지정하세요.")
    source_dir = os.path.abspath(source_dir) if source_dir else ""
    latest = latest_scene_file(source_dir)
    if destination_dir and not os.path.isabs(destination_dir):
        issues.append(u"제출 폴더는 절대 경로로 지정하세요.")
    destination_dir = os.path.abspath(destination_dir) if destination_dir else ""
    final_dir = ""
    if destination_dir:
        try:
            final_dir = resolve_submission_dir(destination_dir, folder_template, latest or "")
        except ValueError as error:
            issues.append(str(error))

    if not source_dir:
        issues.append(u"작업 폴더를 지정하세요.")
    elif not os.path.isdir(source_dir):
        issues.append(u"작업 폴더가 존재하지 않습니다: {}".format(source_dir))
    if not selected_paths:
        issues.append(u"제출할 파일을 선택하세요.")
    patterns = parse_exclusions(exclusions)
    directories, files = _expand_selected_items(
        selected_paths, source_dir, destination_dir, issues, patterns
    )
    selected_scenes = [path for path in files if path.lower().endswith(SCENE_EXTENSIONS)]
    root_scenes = [
        path for path in selected_scenes if _same_path(os.path.dirname(path), source_dir)
    ] if source_dir else []
    if root_scenes and latest:
        if not any(_same_path(path, latest) for path in root_scenes):
            issues.append(
                u"작업 폴더의 최신 씬 {}을 제출 목록에 포함하세요.".format(
                    os.path.basename(latest)
                )
            )
    if selected_scenes and latest and _excluded_path(latest, source_dir, patterns):
        issues.append(u"작업 폴더의 최신 씬이 검색 제외 규칙에 걸립니다. 씬 제출 전에 제외 규칙을 수정하세요.")
    if scene_path and source_dir and not _within(scene_path, source_dir):
        warnings.append(u"직접 지정한 작업 폴더가 현재 Maya 씬 폴더와 다릅니다.")

    if not destination_dir:
        issues.append(u"제출 폴더를 선택하세요.")
    elif not os.path.isdir(destination_dir):
        issues.append(u"제출 폴더가 존재하지 않습니다: {}".format(destination_dir))
    elif not os.access(destination_dir, os.W_OK):
        issues.append(u"제출 폴더에 쓰기 권한이 없습니다: {}".format(destination_dir))

    if selected_scenes and latest and scene_path and not _same_path(latest, scene_path):
        warnings.append(
            u"제출 기준 최신 씬 {}은 현재 열린 Maya 씬과 다릅니다.".format(
                os.path.basename(latest)
            )
        )
    for selected_scene in selected_scenes:
        peer = latest_version_peer(selected_scene, os.path.dirname(selected_scene))
        if peer and not _same_path(peer, selected_scene):
            _, selected_version = _version_info(selected_scene)
            _, peer_version = _version_info(peer)
            if peer_version != selected_version:
                reason = u"버전 번호가 낮음"
            else:
                reason = u"수정 시간이 오래됨"
            issues.append(
                u"낮은 버전 씬 {}은 같은 계열의 최신 파일 {}보다 이전입니다 ({}). 제출 목록에서 빼세요.".format(
                    os.path.basename(selected_scene), os.path.basename(peer), reason
                )
            )

    for is_directory, paths in ((True, directories), (False, files)):
        for source in paths:
            if not final_dir:
                continue
            relative = os.path.relpath(source, source_dir)
            target = os.path.join(final_dir, relative)
            if not _within(target, destination_dir):
                issues.append(u"제출 위치가 선택한 폴더 밖으로 벗어났습니다: {}".format(target))
                continue
            if _same_path(source, target):
                issues.append(u"원본과 제출 위치가 같습니다: {}".format(source))
                continue
            if is_directory and os.path.lexists(target) and not os.path.isdir(target):
                issues.append(u"제출 위치에 폴더 대신 파일이 있습니다: {}".format(target))
                continue
            if not is_directory and os.path.lexists(target):
                issues.append(u"제출 위치에 같은 파일이 이미 있습니다: {}".format(target))
                continue
            try:
                stat = os.stat(source)
                if not os.access(source, os.R_OK):
                    issues.append(u"선택한 항목을 읽을 수 없습니다: {}".format(source))
                    continue
                plan.append({
                    "kind": "directory" if is_directory else "file",
                    "source": source,
                    "target": target,
                    "relative": relative,
                    "size": stat.st_size,
                    "mtime_ns": stat.st_mtime_ns,
                })
            except OSError as error:
                issues.append(u"항목 정보를 읽을 수 없습니다: {} ({})".format(source, error))

    return plan, issues, warnings


class CopyError(Exception):
    def __init__(self, message, completed):
        super(CopyError, self).__init__(message)
        self.completed = completed


def _ensure_directory(path, created_directories):
    missing = []
    current = path
    while current and not os.path.lexists(current):
        missing.append(current)
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    if current and os.path.lexists(current) and not os.path.isdir(current):
        raise IOError(u"폴더 위치에 파일이 있습니다: {}".format(current))
    for directory in reversed(missing):
        os.mkdir(directory)
        created_directories.append(directory)


def copy_plan(plan):
    """검증된 파일과 폴더를 기존 파일을 덮어쓰지 않고 복사한다."""
    completed = []
    created_directories = []
    for entry in plan:
        source = entry["source"]
        target = entry["target"]
        created = False
        try:
            before = os.stat(source)
            if (before.st_size, before.st_mtime_ns) != (entry["size"], entry["mtime_ns"]):
                raise IOError(u"검증 후 원본 파일이 바뀌었습니다.")
            if entry.get("kind", "file") == "directory":
                if not os.path.isdir(source) or os.path.islink(source):
                    raise IOError(u"검증 후 원본 폴더가 바뀌었습니다.")
                _ensure_directory(target, created_directories)
                continue
            if not os.path.isfile(source) or os.path.islink(source):
                raise IOError(u"검증 후 원본 파일이 바뀌었습니다.")
            _ensure_directory(os.path.dirname(target), created_directories)
            source_hash = hashlib.sha256()
            with open(source, "rb") as source_file:
                descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
                created = True
                with os.fdopen(descriptor, "wb") as target_file:
                    while True:
                        chunk = source_file.read(1024 * 1024)
                        if not chunk:
                            break
                        source_hash.update(chunk)
                        target_file.write(chunk)
                    target_file.flush()
                    os.fsync(target_file.fileno())
            after = os.stat(source)
            if (after.st_size, after.st_mtime_ns) != (entry["size"], entry["mtime_ns"]):
                raise IOError(u"복사 중 원본 파일이 바뀌었습니다.")
            if os.path.getsize(target) != entry["size"]:
                raise IOError(u"복사된 파일의 크기가 원본과 다릅니다.")
            target_hash = hashlib.sha256()
            with open(target, "rb") as copied_file:
                while True:
                    chunk = copied_file.read(1024 * 1024)
                    if not chunk:
                        break
                    target_hash.update(chunk)
            if target_hash.digest() != source_hash.digest():
                raise IOError(u"복사된 파일의 내용이 원본과 다릅니다.")
            shutil.copystat(source, target)
            completed.append(target)
        except (OSError, IOError) as error:
            if created:
                try:
                    os.remove(target)
                except OSError:
                    pass
            remaining = []
            for copied in reversed(completed):
                try:
                    os.remove(copied)
                except OSError:
                    remaining.append(copied)
            for directory in reversed(created_directories):
                try:
                    os.rmdir(directory)
                except OSError:
                    pass
            raise CopyError(u"{} 복사 실패: {}".format(entry["relative"], error), remaining)
    return completed
