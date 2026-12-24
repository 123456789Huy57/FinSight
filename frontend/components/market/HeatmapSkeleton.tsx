// Khung chờ cùng chiều cao với bản đồ nhiệt thật, để trang không nhảy khi dữ liệu tới.
const TILES = ['col-span-3 row-span-4', 'col-span-3 row-span-2', 'col-span-2 row-span-2', 'col-span-2 row-span-3',
  'col-span-3 row-span-2', 'col-span-2 row-span-2', 'col-span-2 row-span-1']

export function HeatmapSkeleton({ height }: { height: number }) {
  return (
    <div className="rounded-[18px] bg-[#16181d]" role="status" aria-label="Đang tải bản đồ nhiệt">
      <div className="flex h-[59px] items-center px-5"><div className="h-3.5 w-28 rounded bg-white/10" /></div>
      <div className="p-2 sm:p-3">
        <div className="grid grid-cols-10 grid-rows-4 gap-1 rounded-[10px] bg-[#0f1114] p-1" style={{ height }}>
          {TILES.map((span, i) => <div key={i} className={`${span} animate-pulse rounded-[2px] bg-white/[0.12]`} />)}
        </div>
      </div>
      <div className="h-[34px]" />
    </div>
  )
}
