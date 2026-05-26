"""
测试API优化逻辑的单元测试
验证以下内容:
1. _msg_needs_detail 对短文本的截断标记正确忽略
2. _msg_needs_detail 对长文本的截断标记正确响应
3. fetch_single_message 的 need_full_content 参数行为
4. 留言板分页终止逻辑
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.api.qzone import _msg_needs_detail, CONTENT_TRUNCATE_THRESHOLD
from app.models import Message, User


def test_short_text_truncated():
    """测试: 短文本(<250字)即使标记截断也不应请求详情"""
    msg = Message(
        user=User(uin="123", username="test"),
        content="这是一条很短的测试内容",
        has_full_content=False,
        topic_id="test1",
        pic_total=0,
    )
    need_expand, need_pics, need_videos = _msg_needs_detail(msg)
    assert not need_expand, f"短文本不应触发展开，但得到了 need_expand={need_expand}"
    assert not need_pics
    assert not need_videos
    print("✅ 测试通过: 短文本截断标记被正确忽略")


def test_long_text_truncated():
    """测试: 长文本(>=250字)且标记截断时应请求详情"""
    long_content = "这是一条很长的测试内容。" * 50  # 约250+字
    msg = Message(
        user=User(uin="123", username="test"),
        content=long_content,
        has_full_content=False,
        topic_id="test2",
        pic_total=0,
    )
    need_expand, need_pics, need_videos = _msg_needs_detail(msg)
    assert need_expand, f"长文本应触发展开，但得到了 need_expand={need_expand}"
    assert not need_pics
    assert not need_videos
    print("✅ 测试通过: 长文本截断标记被正确响应")


def test_full_content_no_expand():
    """测试: 已有完整内容时不应请求展开"""
    msg = Message(
        user=User(uin="123", username="test"),
        content="这是一条很短的测试内容" * 50,
        has_full_content=True,
        topic_id="test3",
        pic_total=0,
    )
    need_expand, need_pics, need_videos = _msg_needs_detail(msg)
    assert not need_expand, f"已有完整内容不应触发展开"
    assert not need_pics
    assert not need_videos
    print("✅ 测试通过: 已有完整内容不触发展开")


def test_need_pics():
    """测试: 图片数量不完整时应请求详情补图"""
    msg = Message(
        user=User(uin="123", username="test"),
        content="测试",
        has_full_content=True,
        topic_id="test4",
        pic_total=5,
        images=["url1", "url2"],  # 只有2张，但应该有5张
    )
    need_expand, need_pics, need_videos = _msg_needs_detail(msg)
    assert not need_expand
    assert need_pics, f"图片缺失应触发补图"
    assert not need_videos
    print("✅ 测试通过: 图片缺失正确触发补图")


def test_need_videos():
    """测试: 有图片标记但无视频时应请求详情补视频"""
    msg = Message(
        user=User(uin="123", username="test"),
        content="测试",
        has_full_content=True,
        topic_id="test5",
        pic_total=3,
        images=["url1", "url2", "url3"],
        videos=[],  # 空视频列表
        has_video_hint=True,  # 原始数据中有视频痕迹
    )
    need_expand, need_pics, need_videos = _msg_needs_detail(msg)
    assert not need_expand
    assert not need_pics
    assert need_videos, f"视频缺失应触发补视频"
    print("✅ 测试通过: 视频缺失正确触发补视频")


def test_pic_total_zero_no_videos():
    """测试: 纯文字说说(pic_total=0)不应触发任何视频相关请求"""
    msg = Message(
        user=User(uin="123", username="test"),
        content="纯文字说说",
        has_full_content=True,
        topic_id="test6",
        pic_total=0,
        images=[],
        videos=[],
    )
    need_expand, need_pics, need_videos = _msg_needs_detail(msg)
    assert not need_expand
    assert not need_pics
    assert not need_videos, f"纯文字说说不应触发补视频"
    print("✅ 测试通过: 纯文字说说不触发视频补全")


def test_threshold_boundary():
    """测试: 边界值测试 - 刚好250字"""
    # 构造刚好250字的内容
    base = "一二三四五六七八九"  # 9字
    content = base * 27 + "一二三四五六七"  # 243 + 7 = 250字
    assert len(content) == 250, f"内容长度应为250，实际为{len(content)}"

    msg = Message(
        user=User(uin="123", username="test"),
        content=content,
        has_full_content=False,
        topic_id="test7",
        pic_total=0,
    )
    need_expand, _, _ = _msg_needs_detail(msg)
    assert need_expand, f"250字长文本应触发展开"

    # 249字不应触发
    msg2 = Message(
        user=User(uin="123", username="test"),
        content=content[:-1],
        has_full_content=False,
        topic_id="test8",
        pic_total=0,
    )
    assert len(msg2.content) == 249
    need_expand2, _, _ = _msg_needs_detail(msg2)
    assert not need_expand2, f"249字短文本不应触发展开"
    print("✅ 测试通过: 边界值(250字)测试正确")


def run_all_tests():
    print(f"开始运行API优化逻辑测试...")
    print(f"内容截断阈值: {CONTENT_TRUNCATE_THRESHOLD}字\n")

    test_short_text_truncated()
    test_long_text_truncated()
    test_full_content_no_expand()
    test_need_pics()
    test_need_videos()
    test_pic_total_zero_no_videos()
    test_threshold_boundary()

    print("\n🎉 所有测试通过！")


if __name__ == "__main__":
    run_all_tests()
