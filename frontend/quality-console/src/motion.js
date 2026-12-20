// Keep presentation state separate from validation data.
export function motion(root, signal) {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)')
  let page, series
  const observer = new IntersectionObserver(entries => {
    for (const {target,isIntersecting} of entries)
      target.classList.toggle('visible', isIntersecting)
  })
  signal.addEventListener('abort', () => observer.disconnect())
  root.addEventListener('click', e => {
    if (!e.detail || reduce.matches || !e.target.closest('[data-act]')) return
    const ring = document.createElement('i')
    ring.className = 'click-ring'
    Object.assign(ring.style,{left:e.clientX+'px', top:e.clientY+'px'})
    document.body.append(ring)
    setTimeout(()=>ring.remove(),460)
  }, {signal})
  return (next, key) => {
    observer.disconnect()
    const shell = root.querySelector('.shell')
    if (!shell) { page = null; return }
    if (page !== next) shell.classList.add('enter')
    const plot = root.querySelector('#plot')
    if (plot && (page !== next || key !== series)) plot.classList.add('draw')
    for (const node of root.querySelectorAll('#plot,.waferbody,.bar,.effect')) observer.observe(node)
    page = next
    series = key
  }
}
