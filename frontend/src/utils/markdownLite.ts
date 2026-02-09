/**
 * 경량 마크다운 렌더러
 * 코드블록, 인라인 코드, 굵은글씨, 링크를 HTML로 변환
 * XSS 방지를 위해 HTML 이스케이프 적용
 */

// ============================================
// HTML 이스케이프
// ============================================

/** HTML 특수문자 이스케이프 */
function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;')
}

// ============================================
// 마크다운 변환
// ============================================

/**
 * 경량 마크다운 → HTML 변환
 * 지원 문법: 코드블록(```), 인라인 코드(`), 굵은글씨(**), 링크([text](url))
 * @param markdown - 마크다운 텍스트
 * @returns HTML 문자열
 */
export function renderMarkdownLite(markdown: string): string {
  if (!markdown) return ''

  const lines = markdown.split('\n')
  const result: string[] = []
  let inCodeBlock = false
  let codeBlockContent: string[] = []
  let codeBlockLang = ''

  for (const line of lines) {
    // 코드블록 시작/종료 처리
    if (line.trimStart().startsWith('```')) {
      if (inCodeBlock) {
        // 코드블록 종료
        const langAttr = codeBlockLang ? ` data-lang="${escapeHtml(codeBlockLang)}"` : ''
        result.push(`<pre class="chat-code-block"${langAttr}><code>${codeBlockContent.join('\n')}</code></pre>`)
        codeBlockContent = []
        codeBlockLang = ''
        inCodeBlock = false
      } else {
        // 코드블록 시작
        codeBlockLang = line.trimStart().slice(3).trim()
        inCodeBlock = true
      }
      continue
    }

    if (inCodeBlock) {
      codeBlockContent.push(escapeHtml(line))
      continue
    }

    // 일반 텍스트: HTML 이스케이프 후 인라인 마크다운 변환
    let html = escapeHtml(line)

    // 인라인 코드: `code`
    html = html.replace(/`([^`]+)`/g, '<code class="chat-inline-code">$1</code>')

    // 굵은글씨: **bold**
    html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')

    // 링크: [text](url) — URL 유효성 검사
    html = html.replace(
      /\[([^\]]+)\]\((https?:\/\/[^)]+)\)/g,
      '<a href="$2" target="_blank" rel="noopener noreferrer" class="chat-link">$1</a>'
    )

    result.push(html)
  }

  // 닫히지 않은 코드블록 처리
  if (inCodeBlock && codeBlockContent.length > 0) {
    result.push(`<pre class="chat-code-block"><code>${codeBlockContent.join('\n')}</code></pre>`)
  }

  return result.join('<br>')
}
