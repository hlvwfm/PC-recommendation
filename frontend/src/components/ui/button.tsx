// Kiểu nút theo cách tổ chức shadcn/ui, có asChild qua Radix Slot.
import { Slot } from '@radix-ui/react-slot'
import { cva } from 'class-variance-authority'
import type { ComponentProps } from 'react'
import { twMerge } from 'tailwind-merge'

const styles=cva('button',{variants:{variant:{primary:'button-primary',secondary:'button-secondary',quiet:'button-quiet',ai:'button-ai',danger:'button-danger'},size:{normal:'',small:'button-small',icon:'button-icon'}},defaultVariants:{variant:'secondary',size:'normal'}})
type Props=ComponentProps<'button'>&{asChild?:boolean;variant?:'primary'|'secondary'|'quiet'|'ai'|'danger';size?:'normal'|'small'|'icon'}
export function Button({className,asChild=false,variant,size,type='button',...props}:Props){
  const Tag=asChild?Slot:'button'
  return <Tag className={twMerge(styles({variant,size}),className)} {...(!asChild?{type}:{})} {...props}/>
}
