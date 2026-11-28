"""PDF output guard using the existing JSON publisher's directory/identity guards.

No input writes; same-directory private file, fsync and exclusive hard link.
Only an owned, identity-matched temporary name is ever removed.
"""
import os
import secrets
import stat

from .report_io import (OutputError, _absolute, _check_parent, _identity,
                        _open_directory, _payload_signature, _remove_private,
                        _signature)


def preflight_output(output, boundary):
    """Read-only destination validation; no directory creation or reservation."""
    if not isinstance(output, str) or not os.path.isabs(output):
        raise OutputError('ABSOLUTE_OUTPUT_FILENAME_REQUIRED')
    if output != _absolute(output) or output.endswith('/'):
        raise OutputError('CANONICAL_OUTPUT_FILENAME_REQUIRED')
    target = output
    parent, name = os.path.dirname(target), os.path.basename(target)
    if not name or name in ('.', '..'):
        raise OutputError('OUTPUT_FILENAME_REQUIRED')
    protected = boundary.protected
    if (os.path.commonpath((target, protected)) == protected
            or os.path.commonpath((target, protected)) == target):
        raise OutputError('OUTPUT_ALIASES_EVIDENCE_TREE')
    boundary.check()
    fd, chain = _open_directory(parent)
    try:
        observed = os.fstat(fd)
        if observed.st_uid != os.geteuid() or observed.st_mode & 0o022:
            raise OutputError('OUTPUT_PARENT_MUST_BE_OWNED_AND_NOT_GROUP_OR_WORLD_WRITABLE')
        if boundary.protected_identity in chain:
            raise OutputError('OUTPUT_PARENT_ALIASES_EVIDENCE_TREE')
        try:
            os.stat(name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise OutputError('OUTPUT_ALREADY_EXISTS')
        _check_parent(parent, chain, fd)
        return chain
    finally:
        os.close(fd)


def publish_pdf(output, boundary, writer, *, expected_chain, publication):
    """writer(binary_file) returns only after PdfPages closed the complete PDF.

    A post-link fsync/check failure can leave a COMPLETE final PDF. Signal this
    conservatively; never delete that final name or claim combined success.
    """
    parent_fd = None
    temporary = identity = write_fd = None
    try:
        if preflight_output(output, boundary) != expected_chain:
            raise OutputError('OUTPUT_PARENT_CHANGED_SINCE_PREFLIGHT')
        parent, name = os.path.dirname(output), os.path.basename(output)
        parent_fd, chain = _open_directory(parent)
        if chain != expected_chain:
            raise OutputError('OUTPUT_PARENT_CHANGED_DURING_ACQUISITION')
        temporary = '.statistics-pdf-' + secrets.token_hex(16) + '.tmp'
        write_fd = os.open(temporary, os.O_RDWR | os.O_CREAT | os.O_EXCL |
                           os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=parent_fd)
        identity = _identity(os.fstat(write_fd))
        # Keep the held descriptor for payload verification and fsync.
        with os.fdopen(os.dup(write_fd), 'w+b') as stream:
            writer(stream)
            stream.flush()
        os.fsync(write_fd)
        written = _signature(os.fstat(write_fd))
        if written[3] <= 5:
            raise OutputError('PDF_EMPTY_OR_INCOMPLETE')
        os.lseek(write_fd, 0, os.SEEK_SET)
        if os.read(write_fd, 5) != b'%PDF-':
            raise OutputError('PDF_HEADER_INVALID')
        os.lseek(write_fd, max(0, written[3] - 64), os.SEEK_SET)
        if not os.read(write_fd, 64).rstrip().endswith(b'%%EOF'):
            raise OutputError('PDF_TRAILER_INCOMPLETE')
        held = write_fd
        write_fd = None
        os.close(held)
        _check_parent(parent, expected_chain, parent_fd)
        boundary.check()
        if _signature(os.stat(temporary, dir_fd=parent_fd, follow_symlinks=False)) != written:
            raise OutputError('PDF_TEMPORARY_CHANGED')
        os.link(temporary, name, src_dir_fd=parent_fd,
                dst_dir_fd=parent_fd, follow_symlinks=False)
        publication['final_may_remain'] = True
        if _payload_signature(os.stat(name, dir_fd=parent_fd, follow_symlinks=False)) != written[:-1]:
            raise OutputError('PDF_FINAL_PAYLOAD_CHANGED')
        cleaning = temporary
        temporary = None
        _remove_private(parent_fd, cleaning, identity)
        os.fsync(parent_fd)
        _check_parent(parent, expected_chain, parent_fd)
        boundary.check()
        if _payload_signature(os.stat(name, dir_fd=parent_fd, follow_symlinks=False)) != written[:-1]:
            raise OutputError('PDF_FINAL_CHANGED_BEFORE_COMPLETION')
    finally:
        try:
            if write_fd is not None:
                os.close(write_fd)
        finally:
            try:
                if temporary is not None and identity is not None and parent_fd is not None:
                    _remove_private(parent_fd, temporary, identity)
            finally:
                if parent_fd is not None:
                    os.close(parent_fd)
