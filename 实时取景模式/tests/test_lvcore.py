# -*- coding: utf-8 -*-
"""实时取景模式 · 离线单测（不碰相机、不占机位）

运行：
    cd D:/DSH/work/lumix-s9-mod/实时取景模式
    python -X utf8 -m unittest discover -s tests -v

依赖 S9MENU4.BIN 的用例在文件不存在时自动 skip（fixture 里已有字节级快照）。
"""
from __future__ import annotations

import io
import json
import os
import struct
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import lvcore as L
import lvmodes
import lvregistry

try:
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
    HAVE_CAPSTONE = True
except Exception:
    HAVE_CAPSTONE = False

MODULE_BIN = r"D:/DSH/work/magiclumix-re/res/card/S9MENU4.BIN"
FIXTURE = os.path.join(ROOT, "fixtures", "xpan_forensics.json")


def _fixture() -> dict:
    with io.open(FIXTURE, encoding="utf-8") as fh:
        return json.load(fh)


@unittest.skipUnless(HAVE_CAPSTONE, "capstone 不可用")
class TestEncoderAgainstCapstone(unittest.TestCase):
    """每个编码器的输出都必须被 capstone 解成预期的助记符。"""

    def setUp(self):
        self.md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)

    def dis(self, words):
        blob = b"".join(w.to_bytes(4, "little") for w in words)
        return list(self.md.disasm(blob, 0))

    def check(self, words, mnemonic, op_str):
        got = self.dis(words)
        self.assertEqual(len(got), len(words), "解码条数不对: %r" % (got,))
        self.assertEqual(got[-1].mnemonic, mnemonic)
        self.assertEqual(got[-1].op_str, op_str)

    def test_branches(self):
        self.check([L.enc_b(0x710)], "b", "#0x710")
        self.check([L.enc_bl(0x40)], "bl", "#0x40")
        self.check([L.enc_bcond("ne", 0x20)], "b.ne", "#0x20")
        self.check([L.enc_cbz(0, 0x10, 0)], "cbz", "w0, #0x10")
        self.check([L.enc_cbz(0, 0x10, 1)], "cbz", "x0, #0x10")
        self.check([L.enc_cbnz(15, 0x10, 0)], "cbnz", "w15, #0x10")

    def test_data_processing(self):
        self.check([L.enc_movz(16, 0x1CB0, 1, 0)], "mov", "x16, #0x1cb0")
        self.check([L.enc_movz(0, 0x900, 0, 0)], "mov", "w0, #0x900")
        self.check([L.enc_movk(24, 0x1E3D, 1, 1)], "movk", "x24, #0x1e3d, lsl #16")
        self.check([L.enc_movk(9, 1, 0, 1)], "movk", "w9, #1, lsl #16")
        self.check([L.enc_mov_reg(20, 1, 1)], "mov", "x20, x1")
        self.check([L.enc_uxth(16, 0)], "uxth", "w16, w0")
        self.check([L.enc_add_imm(16, 16, 8, 1)], "add", "x16, x16, #8")
        self.check([L.enc_subs_imm(15, 15, 1, 0)], "subs", "w15, w15, #1")
        self.check([L.enc_cmp_reg(0, 16, 0)], "cmp", "w0, w16")
        self.check([L.enc_cmp_reg(0, 16, 1)], "cmp", "x0, x16")
        self.check(L.enc_cmp_imm(0, 0x20, 0), "cmp", "w0, #0x20")
        self.check(L.enc_cmp_imm(0, 0x1053, 0), "cmp", "w0, w16")
        self.check([L.enc_csel(0, 16, 17, "eq", 0)], "csel", "w0, w16, w17, eq")

    def test_load_store(self):
        self.check([L.enc_ldr(17, 16, 0, 4)], "ldr", "w17, [x16]")
        self.check([L.enc_ldr(2, 16, 0, 8)], "ldr", "x2, [x16]")
        self.check([L.enc_ldr(16, 16, 0, 2)], "ldrh", "w16, [x16]")
        self.check([L.enc_ldr(16, 16, 0, 1)], "ldrb", "w16, [x16]")
        self.check([L.enc_str(17, 16, 0, 4)], "str", "w17, [x16]")
        self.check([L.enc_str(2, 17, 0, 8)], "str", "x2, [x17]")
        self.check([L.enc_ret()], "ret", "")
        self.check([L.enc_br(16)], "br", "x16")

    def test_cache_maintenance(self):
        # 这两个常量来自真实字节反查（模块里 31 + 31 条），不是推导
        self.assertEqual(L.enc_dc_cvau(10), 0xD50B7B2A)
        self.assertEqual(L.enc_ic_ivau(10), 0xD50B752A)
        self.check([L.enc_dc_cvau(12)], "dc", "cvau, x12")
        self.check([L.enc_ic_ivau(12)], "ic", "ivau, x12")
        self.check([L.DSB_ISH], "dsb", "ish")
        self.check([L.DSB_SY], "dsb", "sy")
        self.check([L.ISB], "isb", "")

    def test_mov_imm_variants(self):
        self.assertEqual(len(L.enc_mov_imm(16, 0, 1)), 1)
        self.assertEqual(len(L.enc_mov_imm(16, 0x11C99C894, 1)), 3)
        self.assertEqual(len(L.enc_mov_imm(16, 0xFFFFFFFFFFFFFFFF, 1)), 4)
        self.assertEqual(len(L.enc_mov_imm(16, 0x0000091000001740, 1)), 2)
        got = self.dis(L.enc_mov_imm(16, 0x11C99C894, 1))
        self.assertEqual([g.mnemonic for g in got], ["mov", "movk", "movk"])


class TestBranch(unittest.TestCase):
    def test_roundtrip(self):
        for src, dst in ((0x11C99C890, 0x11E5B7000), (0x11CC86134, 0x11E5B7200)):
            word = L.synth_branch(src, dst)
            self.assertTrue(L.is_branch(word))
            self.assertEqual(L.decode_branch(word, src), dst)

    def test_rejects_misaligned(self):
        with self.assertRaises(L.AsmError):
            L.synth_branch(0x11C99C890, 0x11E5B7002)

    def test_rejects_out_of_range(self):
        with self.assertRaises(L.AsmError):
            L.synth_branch(0x11C99C890, 0x11C99C890 + 200 * 1024 * 1024)

    def test_decode_rejects_non_branch(self):
        with self.assertRaises(L.AsmError):
            L.decode_branch(0xD65F03C0, 0x11C99C890)


class TestValidateHook(unittest.TestCase):
    def base(self, **kw):
        args = dict(address=0x11C99C890, expect=0xA9BE53F3,
                    predicate=L.EqImm(reg=0, imm=314, width=32, uxth=True),
                    action=L.ReturnValue(value=0x900, width=32),
                    name="t", input_regs=("x0",))
        args.update(kw)
        return L.Hook(**args)

    def test_good_hook_passes(self):
        self.assertEqual(L.validate_hook(self.base()), [])

    def test_rejects_out_of_window(self):
        p = L.validate_hook(self.base(address=0x11C99C890 - 0x100000000))
        self.assertTrue(any("outside firmware window" in x for x in p), p)

    def test_rejects_misaligned(self):
        p = L.validate_hook(self.base(address=0x11C99C892))
        self.assertTrue(any("not 4-byte aligned" in x for x in p), p)

    def test_rejects_expect_not_32bit(self):
        p = L.validate_hook(self.base(expect=0x1A9BE53F3))
        self.assertTrue(any("not a 32-bit word" in x for x in p), p)

    def test_rejects_bad_resume(self):
        p = L.validate_hook(self.base(), resume=0x11C99C898)
        self.assertTrue(any("resume" in x for x in p), p)

    def test_rejects_clobber_of_input(self):
        p = L.validate_hook(self.base(clobbers=("x0",)))
        self.assertTrue(any("also an input register" in x for x in p), p)

    def test_rejects_scratch_as_input(self):
        p = L.validate_hook(self.base(input_regs=("x0", "x16")))
        self.assertTrue(any("framework scratch" in x for x in p), p)

    def test_allows_scratch_in_clobbers(self):
        self.assertEqual(L.validate_hook(self.base(clobbers=("x16", "x17"))), [])

    def test_rejects_store_to_address_zero(self):
        h = self.base(action=L.StorePair(dst_a=0, val_a=1, size_a=4,
                                        dst_b=0, val_b=2, size_b=4))
        p = L.validate_hook(h)
        self.assertTrue(any("would fault" in x for x in p), p)

    def test_accepts_store_to_registers(self):
        h = self.base(action=L.StorePair(dst_a="x1", val_a=5952, size_a=4,
                                        dst_b="x2", val_b=2320, size_b=4),
                       input_regs=("x0", "x1", "x2"))
        self.assertEqual(L.validate_hook(h), [])


class TestScratch(unittest.TestCase):
    def test_never_overlaps_occupied(self):
        for size in (16, 64, 192, 512, 1024):
            try:
                base = L.find_scratch(size)
            except ValueError:
                continue
            for name, o0, o1 in L.OCCUPIED:
                self.assertFalse(L.overlaps(base, base + size, o0, o1),
                                 "size=%d 撞上 %s" % (size, name))

    def test_aligned_to_64(self):
        base = L.find_scratch(192)
        self.assertEqual(base & 0x3F, 0)

    def test_rejects_zero_size(self):
        with self.assertRaises(ValueError):
            L.find_scratch(0)


class TestPlan(unittest.TestCase):
    def setUp(self):
        self.mode = lvmodes.get("xpan_6k_24p")

    def test_plan_is_deterministic(self):
        a = lvmodes.build_mode_plan(self.mode, 0x11E5B7000)
        b = lvmodes.build_mode_plan(self.mode, 0x11E5B7000)
        self.assertEqual([op.value for op in a.install.ops],
                         [op.value for op in b.install.ops])

    def test_restore_inverts_install(self):
        plan = lvmodes.build_mode_plan(self.mode, 0x11E5B7000)
        restore = L.build_restore_plan(plan.install)
        self.assertEqual(len(restore), len(plan.install.ops))
        for op, back in zip(plan.install.ops, restore):
            self.assertEqual(back.address, op.address)
            self.assertEqual(back.expect, op.value)   # 恢复前必须是补丁字
            self.assertEqual(back.value, op.expect)    # 写回原字

    def test_every_hook_word_lands_in_scratch(self):
        plan = lvmodes.build_mode_plan(self.mode, 0x11E5B7000)
        lo = 0x11E5B7000
        hi = lo + plan.total_scratch
        for op in plan.install.ops:
            target = L.decode_branch(op.value, op.address)
            self.assertTrue(lo <= target < hi, "0x%x 落在 scratch 外" % target)

    def test_table_written_before_hooks(self):
        plan = lvmodes.build_mode_plan(self.mode, 0x11E5B7000)
        self.assertEqual(len(plan.table_writes), 1)
        addr, blob = plan.table_writes[0]
        self.assertEqual(len(blob), 192)
        self.assertEqual(plan.table_addrs["xpan_crop_24q"], addr)
        self.assertLess(addr, plan.install.scratch_base)

    def test_table_bytes_match_fixture(self):
        fx = _fixture()
        expect = b"".join(struct.pack("<Q", int(v, 16))
                          for v in fx["table_24q_payload_0xa5d0"])
        self.assertEqual(lvmodes.XPAN_CROP_TABLE_24Q, expect)


class TestModesAndRegistry(unittest.TestCase):
    def test_validate_all_clean(self):
        problems = lvmodes.validate_all()
        self.assertEqual(problems, {"xpan_6k_24p": []})

    def test_registry_conflicts_clean(self):
        self.assertEqual(lvregistry.conflicts(), [])

    def test_all_verified_are_no_lv(self):
        ok, detail = lvregistry.all_verified_are_no_lv()
        self.assertTrue(ok, detail)

    def test_hook_addresses_match_fixture(self):
        fx = _fixture()
        resume_hooks = {x["hook"] for x in fx["resume_pointers"]}
        declared = {("0x%08X" % h.address) for h in lvmodes.get("xpan_6k_24p").hooks}
        self.assertTrue(resume_hooks.issubset(declared),
                        "恢复指针推出的钩子必须都在模式里: %s" % (resume_hooks - declared))

    def test_hook_expect_matches_fixture(self):
        fx = _fixture()
        table = {x["hook"]: int(x["expect"], 16) for x in fx["hook_table"]}
        for h in lvmodes.get("xpan_6k_24p").hooks:
            key = "0x%08X" % h.address
            if key in table:
                self.assertEqual(h.expect, table[key], "%s 原字不符" % key)


@unittest.skipUnless(os.path.exists(MODULE_BIN), "S9MENU4.BIN 不在本机")
class TestAgainstRealModule(unittest.TestCase):
    """用真实字节反查 —— 这是编码器常量唯一可信的来源。"""

    @classmethod
    def setUpClass(cls):
        with io.open(MODULE_BIN, "rb") as fh:
            cls.data = fh.read()

    def test_resume_pointers(self):
        for off in (0x750, 0x758, 0x760, 0x768, 0x770, 0x778):
            v = struct.unpack_from("<Q", self.data, off + 0x40)[0]
            hook = v - 4
            self.assertTrue(L.FW_LO <= hook < L.FW_HI, "0x%x 不在固件窗口" % hook)

    def test_hook_table(self):
        for i in range(10):
            base = 0xE318 + 0x18 * i + 0x40
            addr, orig, pad, tgt = struct.unpack_from("<QIIQ", self.data, base)
            self.assertTrue(L.FW_LO <= addr < L.FW_HI)
            self.assertEqual(tgt, 0, "目标字段在文件里应为 0（由重定位表补）")

    def test_predicate_constants(self):
        self.assertEqual(struct.unpack_from("<I", self.data, 0xC1F4 + 0x40)[0], 314)
        self.assertEqual(struct.unpack_from("<I", self.data, 0xC1F8 + 0x40)[0], 4179)
        self.assertEqual(struct.unpack_from("<I", self.data, 0xC1FC + 0x40)[0], 5)

    def test_mode_record_tags(self):
        for base, tag in ((0xDDF0, "S9X#"), (0xDEE0, "S9X)"),
                          (0xDFD0, "S9X%"), (0xE0C0, "S9X$")):
            raw = self.data[base + 0x0C:base + 0x10][::-1].decode("ascii")
            self.assertEqual(raw, tag)

    @unittest.skipUnless(HAVE_CAPSTONE, "capstone 不可用")
    def test_dc_ic_against_real_bytes(self):
        md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
        md.skipdata = True
        code = self.data[0x40:0xA040]
        dc = ic = 0
        for ins in md.disasm(code, 0):
            if ins.size != 4:
                continue
            w = int.from_bytes(ins.bytes, "little")
            if ins.mnemonic == "dc" and ins.op_str.startswith("cvau"):
                rt = int(ins.op_str.split("x")[-1])
                self.assertEqual(L.enc_dc_cvau(rt), w)
                dc += 1
            elif ins.mnemonic == "ic" and ins.op_str.startswith("ivau"):
                rt = int(ins.op_str.split("x")[-1])
                self.assertEqual(L.enc_ic_ivau(rt), w)
                ic += 1
        self.assertEqual(dc, 31)
        self.assertEqual(ic, 31)


if __name__ == "__main__":
    unittest.main(verbosity=2)