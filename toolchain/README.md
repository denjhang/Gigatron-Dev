# GLCC

本机使用 `toolchain/glcc-20251127-2.6.37/`，不提交编译器。`python -I scripts/restore.py <旧Gigatron根目录>` 按清单恢复所需子集，并核对 SHA-256。也可设 `GLCC_ROOT` 指向含 `lib/gigatron-lcc/glcc` 的可信 GLCC 安装根目录，不是 bin 目录。历史 GT1 指纹只保证特定 2.6.37 快照。不要在编译器安装目录中写新工程。
