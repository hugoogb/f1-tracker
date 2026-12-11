const CONTROL_NAME = /^(?:input|textarea|select|Select)$|(?:Input|Textarea|TextArea)(?:Primitive)?$/

const NON_TEXT_TYPES = new Set([
  'checkbox',
  'radio',
  'range',
  'file',
  'color',
  'hidden',
  'button',
  'submit',
  'reset',
  'image',
])

const SMALL_TOKENS = new Set(['2xs', 'xs', 'sm'])

function isSmallSize(value) {
  if (SMALL_TOKENS.has(value)) return true
  const arbitrary = /^\[(?:length:)?(\d*\.?\d+)(px|rem|em)\](?:\/.*)?$/.exec(value)
  if (!arbitrary) return false
  const size = Number(arbitrary[1])
  return arbitrary[2] === 'px' ? size < 16 : size < 1
}

function smallClasses(text) {
  return text.split(/\s+/).filter((token) => {
    const utility = token.split(':').pop() ?? ''
    const match = /^!?text-(.+?)(?:\/[^\]]*)?!?$/.exec(utility)
    if (!match) return false
    const prefix = token.slice(0, token.length - utility.length)
    if (/(?:^|:)(?:placeholder|file|before|after)(?::|$)/.test(prefix)) return false
    return isSmallSize(match[1])
  })
}

function collectStrings(node, scope, seen = new Set()) {
  if (!node || seen.has(node)) return []
  seen.add(node)
  switch (node.type) {
    case 'Literal':
      return typeof node.value === 'string' ? [node.value] : []
    case 'TemplateLiteral':
      return [
        ...node.quasis.map((quasi) => quasi.value.cooked ?? ''),
        ...node.expressions.flatMap((expression) => collectStrings(expression, scope, seen)),
      ]
    case 'JSXExpressionContainer':
      return collectStrings(node.expression, scope, seen)
    case 'BinaryExpression':
    case 'LogicalExpression':
      return [...collectStrings(node.left, scope, seen), ...collectStrings(node.right, scope, seen)]
    case 'ConditionalExpression':
      return [
        ...collectStrings(node.consequent, scope, seen),
        ...collectStrings(node.alternate, scope, seen),
      ]
    case 'CallExpression':
      return node.arguments.flatMap((argument) => collectStrings(argument, scope, seen))
    case 'ArrayExpression':
      return node.elements.flatMap((element) => collectStrings(element, scope, seen))
    case 'ObjectExpression':
      return node.properties.flatMap((property) =>
        property.type === 'Property' && !property.computed && property.key.type === 'Literal'
          ? [String(property.key.value)]
          : property.type === 'Property' && property.computed
            ? collectStrings(property.key, scope, seen)
            : [],
      )
    case 'Identifier': {
      let current = scope
      while (current) {
        const variable = current.set.get(node.name)
        if (variable) {
          return variable.defs.flatMap((def) =>
            def.type === 'Variable' && def.node.init && def.parent?.kind === 'const'
              ? collectStrings(def.node.init, scope, seen)
              : [],
          )
        }
        current = current.upper
      }
      return []
    }
    default:
      return []
  }
}

function resolveValues(node, scope, seen = new Set()) {
  if (!node || seen.has(node)) return []
  seen.add(node)
  switch (node.type) {
    case 'Literal':
      return typeof node.value === 'string' || typeof node.value === 'number' ? [node.value] : []
    case 'TemplateLiteral':
      return node.expressions.length === 0 ? [node.quasis[0]?.value.cooked ?? ''] : []
    case 'ConditionalExpression':
      return [
        ...resolveValues(node.consequent, scope, seen),
        ...resolveValues(node.alternate, scope, seen),
      ]
    case 'LogicalExpression':
      return [...resolveValues(node.left, scope, seen), ...resolveValues(node.right, scope, seen)]
    case 'TSAsExpression':
    case 'TSSatisfiesExpression':
    case 'JSXExpressionContainer':
      return resolveValues(node.expression, scope, seen)
    case 'Identifier': {
      let current = scope
      while (current) {
        const variable = current.set.get(node.name)
        if (variable) {
          return variable.defs.flatMap((def) =>
            def.type === 'Variable' && def.node.init && def.parent?.kind === 'const'
              ? resolveValues(def.node.init, scope, seen)
              : [],
          )
        }
        current = current.upper
      }
      return []
    }
    default:
      return [node]
  }
}

function pixels(value) {
  if (typeof value === 'number') return value
  if (typeof value !== 'string') return null
  const match = /(?:^|\s)(\d*\.?\d+)(px|rem)(?=$|\s|\/)/.exec(value)
  if (!match) return null
  return match[2] === 'rem' ? Number(match[1]) * 16 : Number(match[1])
}

function smallStyles(node, scope) {
  return resolveValues(node, scope).flatMap((style) => {
    if (typeof style !== 'object' || style.type !== 'ObjectExpression') return []
    return style.properties.flatMap((property) => {
      if (property.type !== 'Property' || property.computed) return []
      const key = property.key.type === 'Identifier' ? property.key.name : property.key.value
      if (key !== 'fontSize' && key !== 'font') return []
      return resolveValues(property.value, scope)
        .map(pixels)
        .filter((size) => size !== null && size < 16)
        .map((size) => `${key}: ${size}px`)
    })
  })
}

function attribute(node, name) {
  return node.attributes.find(
    (attr) =>
      attr.type === 'JSXAttribute' && attr.name.type === 'JSXIdentifier' && attr.name.name === name,
  )
}

const rule = {
  meta: {
    type: 'problem',
    docs: {
      description:
        'Form controls need a font size of at least 16px, or iOS Safari zooms the page when one is focused',
    },
    schema: [],
    messages: {
      small:
        '{{classes}} shrinks a form control below 16px; iOS Safari zooms the page when it is focused. Use 16px (text-base) or larger.',
    },
  },
  create(context) {
    return {
      JSXOpeningElement(node) {
        const name =
          node.name.type === 'JSXIdentifier'
            ? node.name.name
            : node.name.type === 'JSXMemberExpression'
              ? node.name.property.name
              : ''
        if (!CONTROL_NAME.test(name)) return
        const type = attribute(node, 'type')
        if (
          type?.value?.type === 'Literal' &&
          typeof type.value.value === 'string' &&
          NON_TEXT_TYPES.has(type.value.value)
        ) {
          return
        }
        const scope = context.sourceCode.getScope(node)
        const className = attribute(node, 'className')
        const classes = className?.value
          ? collectStrings(className.value, scope).flatMap(smallClasses)
          : []
        if (classes.length > 0) {
          context.report({
            node: className,
            messageId: 'small',
            data: { classes: [...new Set(classes)].join(', ') },
          })
        }
        const style = attribute(node, 'style')
        const styles = style?.value ? smallStyles(style.value, scope) : []
        if (styles.length > 0) {
          context.report({
            node: style,
            messageId: 'small',
            data: { classes: [...new Set(styles)].join(', ') },
          })
        }
      },
    }
  },
}

export default rule
