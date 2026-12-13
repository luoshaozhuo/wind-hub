/** Fit the selected prefix of tags, reserving a summary chip only when something is hidden. */
export function visibleTagCount(
  width: number,
  tags: readonly number[],
  overflow: number,
  gap: number,
) {
  let used = tags.reduce((total, tag) => total + tag, 0)
  for (let count = tags.length; count > 1; count--) {
    const hidden = count < tags.length
    if (used + gap * (hidden ? count : count - 1) + (hidden ? overflow : 0) <= width) return count
    used -= tags[count - 1]!
  }
  return 1
}
