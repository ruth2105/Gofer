import React, { createContext, useContext, useState, useRef, useEffect } from 'react';
import { cn } from '@/lib/utils';
import { ChevronDown } from 'lucide-react';

// Context for compound component pattern
interface SelectContextValue {
  value: string;
  onValueChange: (value: string) => void;
  options: Map<string, string>;
  registerOption: (value: string, label: string) => void;
}

const SelectContext = createContext<SelectContextValue | null>(null);

// Root Select component
interface SelectRootProps {
  value: string;
  onValueChange: (value: string) => void;
  children: React.ReactNode;
  disabled?: boolean;
}

export function Select({ value, onValueChange, children, disabled }: SelectRootProps) {
  const [options, setOptions] = useState<Map<string, string>>(new Map());
  
  const registerOption = (optionValue: string, label: string) => {
    setOptions(prev => {
      const newMap = new Map(prev);
      newMap.set(optionValue, label);
      return newMap;
    });
  };
  
  return (
    <SelectContext.Provider value={{ value, onValueChange, options, registerOption }}>
      <div className="relative w-full">{children}</div>
    </SelectContext.Provider>
  );
}

// SelectTrigger component
interface SelectTriggerProps {
  children: React.ReactNode;
  className?: string;
  disabled?: boolean;
}

export function SelectTrigger({ children, className, disabled }: SelectTriggerProps) {
  return (
    <div className={cn(
      'flex items-center justify-between w-full px-4 py-2.5 pr-10 border rounded-lg transition-all duration-200',
      'text-gray-900 bg-white cursor-pointer',
      'focus-within:outline-none focus-within:ring-4',
      'border-gray-300',
      'focus-within:border-primary-600 focus-within:ring-brand-gold/25',
      'hover:border-gray-400',
      disabled && 'bg-gray-100 text-gray-500 cursor-not-allowed hover:border-gray-300',
      className
    )}>
      <div className="flex-1">{children}</div>
      <ChevronDown size={18} className="text-gray-400 pointer-events-none absolute right-3" />
    </div>
  );
}

// SelectValue component
interface SelectValueProps {
  placeholder?: string;
}

export function SelectValue({ placeholder }: SelectValueProps) {
  const context = useContext(SelectContext);
  if (!context) return <span className="text-gray-500">{placeholder || 'Select...'}</span>;
  
  const { value, options } = context;
  const label = options.get(value);
  
  return label ? <span>{label}</span> : <span className="text-gray-500">{placeholder || 'Select...'}</span>;
}

// SelectContent component (wrapper for select options)
interface SelectContentProps {
  children: React.ReactNode;
  className?: string;
}

export function SelectContent({ children, className }: SelectContentProps) {
  const context = useContext(SelectContext);
  if (!context) return null;
  
  const { value, onValueChange } = context;
  
  return (
    <select
      value={value}
      onChange={(e) => onValueChange(e.target.value)}
      className={cn(
        'absolute inset-0 w-full h-full opacity-0 cursor-pointer',
        className
      )}
    >
      {children}
    </select>
  );
}

// SelectItem component
interface SelectItemProps {
  value: string;
  children: React.ReactNode;
  disabled?: boolean;
}

export function SelectItem({ value, children, disabled }: SelectItemProps) {
  const context = useContext(SelectContext);
  const mounted = useRef(false);
  
  useEffect(() => {
    if (context && !mounted.current) {
      const label = typeof children === 'string' ? children : value;
      context.registerOption(value, label);
      mounted.current = true;
    }
  }, [context, value, children]);
  
  return (
    <option value={value} disabled={disabled}>
      {children}
    </option>
  );
}
