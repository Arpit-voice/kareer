import { Fragment, type ReactNode } from 'react'

function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**')) return <strong key={i}>{part.slice(2, -2)}</strong>
    if (part.startsWith('`') && part.endsWith('`')) return <code key={i}>{part.slice(1, -1)}</code>
    return <Fragment key={i}>{part}</Fragment>
  })
}

export function MessageContent({ text }: { text: string }) {
  const blocks = text.trim().split(/\n\s*\n/)
  return <>{blocks.map((block, index) => {
    const lines = block.split('\n').map(line => line.trim()).filter(Boolean)
    if (lines.length >= 2 && lines[0].startsWith('|') && /^\|[\s:|-]+\|$/.test(lines[1])) {
      const cells = (row: string) => row.replace(/^\||\|$/g, '').split('|').map(cell => cell.trim())
      return <div className="message-table" key={index}><table><thead><tr>{cells(lines[0]).map((cell, i) => <th key={i}>{inline(cell)}</th>)}</tr></thead><tbody>{lines.slice(2).map((row, i) => <tr key={i}>{cells(row).map((cell, j) => <td key={j}>{inline(cell)}</td>)}</tr>)}</tbody></table></div>
    }
    if (lines.every(line => /^[-*•]\s+/.test(line))) return <ul key={index}>{lines.map((line, i) => <li key={i}>{inline(line.replace(/^[-*•]\s+/, ''))}</li>)}</ul>
    if (lines.every(line => /^\d+[.)]\s+/.test(line))) return <ol key={index}>{lines.map((line, i) => <li key={i}>{inline(line.replace(/^\d+[.)]\s+/, ''))}</li>)}</ol>
    if (lines.length === 1 && /^#{1,3}\s/.test(lines[0])) return <strong className="message-heading" key={index}>{inline(lines[0].replace(/^#{1,3}\s+/, ''))}</strong>
    return <p key={index}>{lines.map((line, i) => <Fragment key={i}>{i > 0 && <br />}{inline(line)}</Fragment>)}</p>
  })}</>
}
