"""Linux file primitives for the local automation station.

Input/output directories can live outside the application. Pin each path
component and operate on leaf names relative to an open directory descriptor.
"""
from contextlib import contextmanager
import hashlib
import errno
import os
from pathlib import Path
import stat
import secrets

DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
READ_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
CREATE_FLAGS = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
CHUNK = 1024**2


class Changed(ValueError):
    """A file is still being written or a directory entry changed mid-read."""


def absolute(path):
    raw = os.fspath(path)
    if not isinstance(raw, str) or not raw or any(ord(c) < 32 for c in raw):
        raise ValueError("请填写有效的绝对目录路径。")
    p = Path(raw).expanduser()
    if not p.is_absolute() or p.anchor != "/" or len(p.parts) < 2 or ".." in p.parts:
        raise ValueError("请选择绝对路径，不支持根目录或上级跳转。")
    return p


def leaf(name):
    if not isinstance(name, str) or name in ("", ".", "..") or "/" in name or "\0" in name:
        raise ValueError("文件名无效。")
    return name


@contextmanager
def directory(path, *, create=False, private=False):
    """Reject symlinks in every component, including a swapped parent."""
    p = absolute(path)
    fd = os.open("/", DIR_FLAGS)
    try:
        for part in p.parts[1:]:
            if create:
                try:
                    os.mkdir(part, mode=0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            nxt = os.open(part, DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = nxt
        info = os.fstat(fd)
        if private and (info.st_uid != os.geteuid() or info.st_mode & 0o077):
            raise ValueError("工作站专用目录须归当前用户所有，权限应为 0700。")
        yield fd
    finally:
        os.close(fd)


def identity(fd):
    st = os.fstat(fd)
    return f"{st.st_dev}:{st.st_ino}"


def signature(st):
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        raise Changed("只接受没有符号链接或硬链接的普通文件。")
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def inspect(fd, name):
    return signature(os.stat(leaf(name), dir_fd=fd, follow_symlinks=False))


@contextmanager
def regular(fd, name, expected=None):
    """Open only a single-link regular file and verify an optional prior stat."""
    with os.fdopen(os.open(leaf(name), READ_FLAGS, dir_fd=fd), "rb") as src:
        found = signature(os.fstat(src.fileno()))
        if expected is not None and found != tuple(expected):
            raise Changed("文件已变化，等待写入结束。")
        yield src, found


def read_verified(fd, name, expected, dest=None):
    """Hash and optionally copy the same bytes, rejecting growth and replacement."""
    with regular(fd, name, expected) as (src, before):
        digest = hashlib.sha256()
        remaining = before[2]
        while remaining:
            chunk = src.read(min(CHUNK, remaining))
            if not chunk:
                raise Changed("文件在读取期间变短。")
            if dest is not None:
                dest.write(chunk)
            digest.update(chunk)
            remaining -= len(chunk)
        if src.read(1) or signature(os.fstat(src.fileno())) != before or inspect(fd, name) != before:
            raise Changed("文件在读取期间已修改或替换。")
        return digest.hexdigest()


def create_private(fd, name):
    return os.fdopen(os.open(leaf(name), CREATE_FLAGS, 0o600, dir_fd=fd), "wb")


def sync(file):
    file.flush()
    os.fsync(file.fileno())


def publish(fd, source, name):
    """Expose one fully synced file, without overwriting an existing directory entry."""
    name = leaf(name)
    hidden = ""
    try:
        out_fd = os.open(".", os.O_TMPFILE | os.O_WRONLY | os.O_CLOEXEC, 0o600, dir_fd=fd)
    except OSError as exc:
        if exc.errno not in (errno.EOPNOTSUPP, errno.EISDIR, errno.ENOSYS, errno.EINVAL):
            raise
        hidden = ".fangcun-" + secrets.token_hex(16) + ".part"
        out_fd = os.open(hidden, CREATE_FLAGS, 0o600, dir_fd=fd)
    with os.fdopen(out_fd, "wb") as out:
        try:
            source.seek(0)
            while chunk := source.read(CHUNK):
                out.write(chunk)
            sync(out)
            # The only followed link is our own descriptor in procfs. A substituted
            # name in the destination cannot redirect the write or the link.
            os.link(f"/proc/self/fd/{out.fileno()}", name, dst_dir_fd=fd, follow_symlinks=True)
        finally:
            if hidden:
                try:
                    current = os.stat(hidden, dir_fd=fd, follow_symlinks=False)
                    if os.path.samestat(current, os.fstat(out.fileno())):
                        os.unlink(hidden, dir_fd=fd)
                except FileNotFoundError:
                    pass
    os.fsync(fd)
