export type GarmentKind = 'tee' | 'knit' | 'hoodie' | 'shirt' | 'jacket' | 'coat'

export interface RailGarment {
  id: string
  name: string
  description?: string
  kind?: GarmentKind
  color?: string
  trim?: string
  image?: string
  backImage?: string
  sideImage?: string
  tag?: string
  details?: string[]
}

export interface ClothingRailHeroLabels {
  front: string
  back: string
  close: string
  show: string
}
