import { useState, useRef } from 'react'
import { Upload, FileText, Loader2 } from 'lucide-react'
import styles from './UploadZone.module.css'

export default function UploadZone({ onUploaded, loading, progress }) {
  const [dragging, setDragging] = useState(false)
  const inputRef = useRef()

  function handleFile(file) {
    if (!file || !file.name.endsWith('.pdf')) return alert('Please upload a PDF file.')
    onUploaded(file)
  }

  function onDrop(e) {
    e.preventDefault()
    setDragging(false)
    handleFile(e.dataTransfer.files[0])
  }

  return (
    <div className={styles.wrapper}>
      <div
        className={`${styles.zone} ${dragging ? styles.drag : ''} ${loading ? styles.busy : ''}`}
        onClick={() => !loading && inputRef.current.click()}
        onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
      >
        <input ref={inputRef} type="file" accept=".pdf" hidden onChange={(e) => handleFile(e.target.files[0])} />

        {loading ? (
          <div className={styles.loadingState}>
            <Loader2 size={32} className={styles.spin} />
            <p className={styles.label}>Uploading & ingesting…</p>
            <div className={styles.bar}><div className={styles.fill} style={{ width: `${progress}%` }} /></div>
            <span className={styles.pct}>{progress}%</span>
          </div>
        ) : (
          <div className={styles.idleState}>
            <div className={styles.iconWrap}>
              <FileText size={28} />
            </div>
            <p className={styles.label}>Drop your contract PDF here</p>
            <p className={styles.sub}>or click to browse</p>
            <div className={styles.hint}>
              <Upload size={12} />
              <span>PDF files only</span>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}