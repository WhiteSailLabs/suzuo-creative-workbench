import { useState, type ImgHTMLAttributes } from 'react'

// Image that degrades to a quiet placeholder when the file is not delivered yet.
export function SafeImage({ placeholder = '图片待补充', className, alt, ...props }: ImgHTMLAttributes<HTMLImageElement> & { placeholder?: string }) {
  const [failed, setFailed] = useState(false)
  if (failed) return <div className={`safe-image-placeholder${className ? ` ${className}` : ''}`} role="img" aria-label={`${alt ?? '图片'}（${placeholder}）`}><span>{placeholder}</span></div>
  return <img {...props} className={className} alt={alt} onError={() => setFailed(true)} />
}
