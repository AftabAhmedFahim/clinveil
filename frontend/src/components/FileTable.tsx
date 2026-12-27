import { formatNumber, formatPercent } from '../format'
import type { QualityFileSummary } from '../types'
import { TableScroll } from './ui/TableScroll'

/** Row counts for each input file. Used on Overview, and on Data quality with the share kept. */
export function FileTable({
  files,
  showKeptShare = false,
}: {
  files: QualityFileSummary[]
  showKeptShare?: boolean
}) {
  return (
    <TableScroll label="Row counts by file">
      <table className="cb-table">
        <thead>
          <tr>
            <th scope="col">File</th>
            <th scope="col" className="num">Read</th>
            <th scope="col" className="num">Kept</th>
            <th scope="col" className="num">Rejected</th>
            <th scope="col" className="num">Removed</th>
            {showKeptShare && <th scope="col" className="num">Kept %</th>}
          </tr>
        </thead>
        <tbody>
          {files.map((file) => (
            <tr key={file.file}>
              <th scope="row">{file.file}</th>
              <td className="num">{formatNumber(file.read)}</td>
              <td className="num">{formatNumber(file.kept)}</td>
              <td className="num">{formatNumber(file.rejected)}</td>
              <td className="num">{formatNumber(file.removed)}</td>
              {showKeptShare && <td className="num">{formatPercent(file.kept, file.read)}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </TableScroll>
  )
}
