"""按需检索工作区内的历史模型画像。只检查声明的文件，不读取或执行源模型。"""
import json
from pathlib import Path, PureWindowsPath


LIBRARY = Path('knowledge/caes_model_library')


def component(name):
    # 只接受单层目录名或文件名，包括在非 Windows 环境中检查 Windows 路径。
    return (isinstance(name, str) and name.strip(' .') and name == name.rstrip(' .')
            and PureWindowsPath(name).name == name and ':' not in name and '\0' not in name)


def local(path):
    if path.is_symlink() or getattr(path, 'is_junction', lambda: False)():
        raise ValueError('不使用链接或目录联接')
    return path


def profile(group):
    path = local(local(group) / 'model_profile.json')
    if not path.is_file():
        raise ValueError('缺少画像或组目录')
    rec = json.loads(path.read_text(encoding='utf-8-sig'))
    required = ('id', 'title', 'units', 'reliability_note', 'release_status')
    if not isinstance(rec, dict) or not all(isinstance(rec.get(k), str) and rec[k].strip() for k in required):
        raise ValueError('缺少画像标识、标题、单位、证据说明或发布状态')
    for key in ('transferable', 'do_not_copy', 'open_questions'):
        if not isinstance(rec.get(key), list) or not all(isinstance(x, str) for x in rec[key]):
            raise ValueError('画像字段应为文本列表：' + key)
    # 摘要必须显式声明，不能将缺少附件的完整组自动降级为摘要。
    mode = rec.get('profile_mode', 'with_sources')
    if mode == 'summary_only':
        if any(k in rec for k in ('source_dir', 'source_file', 'source_files', 'derived_inp')):
            raise ValueError('仅画像组不得声明源文件或派生输入')
        if (group / 'source_model').exists():
            raise ValueError('仅画像组不能同时提供 source_model')
        return rec
    if mode != 'with_sources':
        raise ValueError('未知的 profile_mode')
    expected = (LIBRARY / group.name / 'source_model').as_posix()
    if rec.get('source_dir') != expected:
        raise ValueError('source_dir 应指向本组 source_model')
    folder = local(group / 'source_model')
    if ('source_files' in rec) == ('source_file' in rec):
        raise ValueError('source_file 与 source_files 须择一填写')
    names = rec.get('source_files', [rec.get('source_file')])
    if not isinstance(names, list) or not names or not all(component(x) for x in names):
        raise ValueError('源文件须为组内单一文件名')
    if 'derived_inp' in rec:
        derived = rec['derived_inp']
        if not isinstance(derived, str) or not derived.startswith(expected + '/'):
            raise ValueError('派生输入须位于本组 source_model')
        name = derived[len(expected) + 1:]
        if not component(name):
            raise ValueError('派生输入路径无效')
        names = names + [name]
    for name in names:
        source = local(folder / name)
        if not source.is_file() or not source.stat().st_size:
            raise ValueError('声明的源文件或派生输入缺失或为空')
    return rec


def search(project, query, groups, all_groups):
    if not groups and not all_groups:
        print('未读取画像。请指定已获准的 --group 组目录名；仅整库获准时用 --all。')
        return 0 if not query else 2
    if groups and not all(component(name) for name in groups):
        raise ValueError('请提供组目录名，不是路径')
    root = local(local(Path(project) / 'knowledge') / LIBRARY.name)
    if not root.exists():
        print('可选历史模型库未安装；可查方法资料和 abq cases。')
        return 0
    if not root.is_dir():
        raise ValueError('模型库路径不是目录')
    selected = (sorted(p for p in root.iterdir() if p.is_symlink() or p.is_dir())
                if all_groups else [root / name for name in dict.fromkeys(groups)])
    hits = skipped = 0
    for group in selected:
        try:
            rec = profile(group)
        except (ValueError, OSError, RecursionError) as exc:
            print('跳过 %s：%s' % (group.name, exc))
            skipped += 1
            continue
        text = ' '.join([rec['id'], rec['title'], str(rec.get('category', ''))] + rec['transferable']).casefold()
        if query and not any(q.casefold() in text for q in query):
            continue
        hits += 1
        print('%s | %s | 发布状态：%s' % (rec['id'], rec['title'], rec['release_status']))
        print('  仅画像：不含原件，不可据此复用工程状态。' if rec.get('profile_mode') == 'summary_only'
              else '  含声明的源文件；尚未读取其内容。')
        print('  ' + (LIBRARY / group.name / 'model_profile.json').as_posix())
    print('历史模型：范围内 %d 组，匹配 %d 组，跳过 %d 组。文件存在不代表授权或验证通过。' %
          (len(selected), hits, skipped))
    if not hits:
        print('没有可用匹配；可查方法资料和 abq cases。指定源模型缺失时请工程师补充。')
    return 0
