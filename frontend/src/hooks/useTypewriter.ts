/**
 * 打字机效果 Hook
 *
 * 当 `text` 发生变化时，将文字从空字符串逐步显示为完整内容，模拟打字机效果。
 * 适用于 AI 助手消息的文字解读部分，使长文本的呈现更加自然流畅。
 *
 * @param text     目标文本（完整内容）
 * @param enabled  是否启用动画（false 时直接返回完整文本）
 * @param charsPerTick 每次 tick 追加的字符数（越大越快）
 */
import { useState, useEffect, useRef } from 'react'

export function useTypewriter(
  text: string,
  enabled: boolean = true,
  charsPerTick: number = 4,
): string {
  const [displayed, setDisplayed] = useState(enabled ? '' : text)
  const prevEnabledRef = useRef(enabled)
  const prevTextRef = useRef(text)
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null)

  const startAnimation = (target: string) => {
    if (timerRef.current) clearInterval(timerRef.current)
    if (!target) {
      setDisplayed('')
      return
    }
    let idx = 0
    // 根据文本长度动态调整速度和步长
    const speed = target.length > 300 ? 10 : target.length > 100 ? 15 : 25
    const chars = target.length > 500 ? Math.ceil(target.length / 80) : charsPerTick

    timerRef.current = setInterval(() => {
      idx += chars
      if (idx >= target.length) {
        setDisplayed(target)
        if (timerRef.current) clearInterval(timerRef.current)
      } else {
        setDisplayed(target.slice(0, idx))
      }
    }, speed)
  }

  useEffect(() => {
    const justEnabled = !prevEnabledRef.current && enabled
    const textChanged = enabled && text !== prevTextRef.current

    prevEnabledRef.current = enabled
    prevTextRef.current = text

    if (!enabled) {
      // 禁用时同步显示完整文本，清理动画
      if (timerRef.current) clearInterval(timerRef.current)
      setDisplayed(text)
      return
    }

    if (justEnabled || textChanged) {
      // enabled 刚变 true，或 enabled 状态下文本更新 → 启动动画
      setDisplayed('')
      startAnimation(text)
    }

    return () => {
      if (timerRef.current) clearInterval(timerRef.current)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text, enabled])

  return displayed
}
