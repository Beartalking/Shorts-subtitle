# How I Built a One-Command Video Subtitle Pipeline with Claude Code

## Situation

I record a lot of podcast interviews. Short clips — 30 seconds to 2 minutes — the kind of content that works on YouTube Shorts, Instagram Reels, LinkedIn, Twitter, and WeChat.

The problem? Every single clip needs:
- English subtitles (burned into the video)
- Chinese subtitles (for my Chinese-speaking audience)
- A transcript
- Social media titles and descriptions — different for each platform
- Two versions of each video (EN and ZH)

I was doing this manually. Three separate scripts. Multiple steps. Copy-pasting between tools. For four videos, it would take me the better part of an afternoon.

I kept thinking: this should be one command.

## Task

Build a single Python script that takes a folder of raw video clips and outputs everything — subtitles, translations, burned videos, titles, descriptions — ready to post. One command. Drop files in, get content out.

The requirements were specific:
- Bold white ALL CAPS English subtitles with a clean outline
- Chinese subtitles with a heavier font weight
- Different styling for portrait vs landscape videos (because the font that looks great on a vertical short looks terrible on a 16:9 interview)
- Titles and descriptions tailored per platform — casual for YouTube Shorts and Instagram, professional for LinkedIn, bilingual for Twitter and WeChat
- Handle special characters in filenames (my clips come from Riverside with commas, ampersands, apostrophes in the names)

## Action

I paired with Claude Code to build this. And I mean actually paired — not "write me a script." It was more like a design process. Iterative. Visual. Opinionated.

Here's how it went:

**First pass**: Claude built the unified `process.py` — combining patterns from my three existing scripts into a single 7-step pipeline. Whisper for transcription, Claude API for translation, FFmpeg for burning. Took about 10 minutes.

**Then we tested it.** I dropped in a real video. The subtitles worked, but they were massive — covering the entire screen. So we adjusted. Font size down from 28 to 12. Tested again. Shadow too deep. Brought it down. English letter spacing too wide. Tightened it. Chinese font too thin. Switched to Noto Sans SC Black.

**Every iteration was**: change the parameter, re-burn, check the video, adjust. Like a design review, except my design tool was a terminal.

**Landscape support** came next. I threw in a 4K 16:9 interview clip and — as expected — the portrait style didn't translate. So we added auto-detection. The script now reads the video dimensions and picks the right style automatically. Or you can force it with `--landscape`.

**Translation and metadata** were the final pieces. Without an API key, the pipeline still works — you get English subtitles and burned videos. With the API, you get Chinese translations and platform-specific titles and descriptions. Graceful degradation. No hard dependencies.

The whole build took one session. The script is about 600 lines. One file. No framework. No dependencies beyond FFmpeg, Whisper, and optionally the Anthropic SDK.

## Result

Now my workflow is:

```bash
python3 process.py -i ./videos -o ./output
```

That's it. Four videos processed. Eight burned videos (EN + ZH for each). Four transcripts. Four sets of titles and descriptions. One summary file I can open and copy-paste from when posting.

What used to take an afternoon takes minutes.

But here's what I actually learned from this process:

**Claude Code is a design tool.** Not in the Figma sense. In the "I have a vision, let me iterate toward it" sense. I didn't write a spec. I didn't plan every detail upfront. I tested, I looked at the output, I said "the shadow is too deep" or "the spacing is too wide" — and we adjusted. That's designing.

**The best automation is the one you actually use.** I had three scripts before. They worked. But the friction of running them in sequence, remembering the right flags, copy-pasting between steps — that friction meant I'd procrastinate on processing videos. One command removes that friction entirely.

**Don't assume, just get on it.** (Yes, I'm quoting myself from one of the videos.) I could have spent days planning the perfect architecture. Instead, we built a working version in minutes, then refined it by actually using it. The best way to know if a font size works is to burn it into a video and look at it on your phone.

The code is on GitHub. It's one file. You can read it, fork it, adapt it. If you're creating bilingual content and burning subtitles is eating your time, this might save you a few afternoons.

---

# 我如何用 Claude Code 搭建了一个一键字幕处理流水线

## 情境 (Situation)

我录了很多播客访谈。短视频片段——30秒到2分钟——适合发在 YouTube Shorts、Instagram Reels、LinkedIn、Twitter 和微信上的那种。

问题是什么？每一个片段都需要：
- 英文字幕（烧录到视频里）
- 中文字幕（给中文受众看）
- 文字稿
- 社交媒体标题和介绍——每个平台还不一样
- 每个视频两个版本（英文版和中文版）

我之前是手动处理的。三个不同的脚本。多个步骤。在不同工具之间复制粘贴。四个视频下来，半个下午就没了。

我一直在想：这应该是一个命令就搞定的事。

## 任务 (Task)

做一个 Python 脚本，把一个文件夹的原始视频丢进去，所有东西都出来——字幕、翻译、烧录好的视频、标题、介绍——直接可以发。一个命令。丢文件进去，内容出来。

需求很具体：
- 英文字幕要粗体白色全大写，带干净的描边
- 中文字幕要用更粗的字体
- 竖屏和横屏视频要用不同的样式（竖屏短视频上好看的字体，到16:9的访谈视频上就很难看）
- 标题和介绍要按平台定制——YouTube Shorts 和 Instagram 轻松一点，LinkedIn 专业一点，Twitter 和微信用中文
- 要能处理文件名里的特殊字符（我的片段从 Riverside 导出来，名字里有逗号、&号、撇号）

## 行动 (Action)

我和 Claude Code 搭档来做这件事。真的是搭档——不是"帮我写个脚本"那种。更像是一个设计流程。迭代式的。视觉化的。有态度的。

过程是这样的：

**第一版**：Claude 把我现有的三个脚本合并成一个统一的 `process.py`——7步流水线。用 Whisper 转录，Claude API 翻译，FFmpeg 烧录。大概10分钟。

**然后我们开始测试。** 我丢了一个真实视频进去。字幕是出来了，但巨大——占了整个屏幕。于是调整。字号从28降到12。再测。阴影太深。调低。英文字间距太宽。收紧。中文字体太细。换成 Noto Sans SC Black。

**每一次迭代都是**：改参数，重新烧录，看视频，调整。就像设计评审，只不过我的设计工具是终端。

**横屏支持**是接下来做的。我丢了一个 4K 16:9 的访谈片段进去——意料之中——竖屏的样式用在横屏上不行。所以我们加了自动检测。脚本现在会读取视频尺寸，自动选择合适的样式。你也可以用 `--landscape` 强制指定。

**翻译和元数据**是最后的部分。没有 API key，流水线照样跑——你能得到英文字幕和烧录好的视频。有了 API key，就能得到中文翻译和按平台定制的标题介绍。优雅降级。没有硬性依赖。

整个搭建用了一个会话。脚本大约600行。一个文件。没有框架。除了 FFmpeg、Whisper 和可选的 Anthropic SDK 之外没有任何依赖。

## 结果 (Result)

现在我的工作流是：

```bash
python3 process.py -i ./videos -o ./output
```

就这样。四个视频处理完毕。八个烧录好的视频（每个视频英文版和中文版）。四份文字稿。四套标题和介绍。一个汇总文件，发布时直接打开复制粘贴。

之前要花半个下午的事，现在几分钟就搞定了。

但这个过程中我真正学到的是：

**Claude Code 是一个设计工具。** 不是 Figma 那种意义上的。是"我有一个愿景，让我迭代着去实现它"那种。我没有写需求文档。我没有提前规划每个细节。我测试，我看输出，我说"阴影太深了"或者"字间距太宽了"——然后我们调整。这就是在做设计。

**最好的自动化是你真正会去用的那种。** 我之前有三个脚本。它们能用。但按顺序运行它们、记住正确的参数、在步骤之间复制粘贴的那种摩擦——这种摩擦让我总是拖延处理视频。一个命令消除了所有摩擦。

**别假设，赶紧上手。**（没错，我在引用我自己视频里的话。）我可以花好几天规划完美的架构。但实际上，我们几分钟就做出了一个能用的版本，然后通过实际使用来打磨它。想知道字号合不合适，最好的方法就是烧录到视频里，在手机上看一眼。

代码在 GitHub 上。就一个文件。你可以读、可以 fork、可以改。如果你也在做双语内容，烧录字幕正在消耗你的时间，这个工具也许能帮你省下几个下午。
