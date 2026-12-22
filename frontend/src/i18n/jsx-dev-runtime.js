import * as React from 'react/jsx-dev-runtime'
import { translateProps } from './jsx-runtime.js'

export const Fragment = React.Fragment
export const jsxDEV = (type, props, ...rest) => React.jsxDEV(type, translateProps(type, props), ...rest)
