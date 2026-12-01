"""Bounded exact rational fast path, using the same grammar as the worker.
No floating point is used to decide correctness. Unsupported symbolic operations
fall back to the isolated worker; domain/size errors do not.
"""
from decimal import Decimal, localcontext
from fractions import Fraction
from math import comb, factorial, isqrt, prod
from utils.math_worker import MathError, VARIABLES, CONSTANTS

MAX_BITS = 2048
MAX_COUNT = 10**12

class SymbolicRequired(Exception):
    pass


def validate_tree(node, bound=frozenset()):
    """Reject unknown free variables and bad arities before launching SymPy."""
    kind = node[0]
    if kind == 'number': return
    if kind == 'name':
        if node[1] not in CONSTANTS and node[1] not in bound:
            raise MathError('Unbound variable. Use it inside sum, prod, integral or diff.')
        return
    if kind == 'unary': return validate_tree(node[2], bound)
    if kind == 'binary':
        validate_tree(node[2], bound); validate_tree(node[3], bound); return
    name, args = node[1:]
    if name in ('sum','prod','integral','int','diff'):
        if len(args) != (3 if name == 'diff' else 4) or args[1][0] != 'name' or args[1][1] not in VARIABLES:
            raise MathError('Invalid function arguments. See /count help.')
        validate_tree(args[0], bound | {args[1][1]})
        for arg in args[2:]: validate_tree(arg, bound)
    else:
        allowed = (2,) if name in ('mod','binomial') else (1,2) if name == 'log' else (1,)
        if len(args) not in allowed: raise MathError('Incorrect number of function arguments.')
        for arg in args: validate_tree(arg, bound)


def guard(value):
    if value.numerator.bit_length() > MAX_BITS or value.denominator.bit_length() > MAX_BITS:
        raise MathError('Intermediate number too large.')
    return value


def integer(value, limit=None):
    if value.denominator != 1 or (limit is not None and abs(value) > limit):
        raise MathError('Expected a bounded integer argument.')
    return value.numerator


def modulo(a,b):
    a,b=integer(a),integer(b)
    if not b: raise MathError('Modulo by zero.')
    return Fraction(a % b)


def visit(node):
    kind=node[0]
    if kind=='number': return guard(Fraction(node[1]))
    if kind=='name': raise SymbolicRequired
    if kind=='unary':
        value=visit(node[2]); return value if node[1]=='+' else -value
    if kind=='binary':
        op=node[1]; a,b=visit(node[2]),visit(node[3])
        if op=='+': return guard(a+b)
        if op=='-': return guard(a-b)
        if op=='*': return guard(a*b)
        if op in ('mod','%'): return modulo(a,b)
        if op=='/':
            if not b: raise MathError('Division by zero.')
            return guard(a/b)
        if abs(b)>100: raise MathError('Exponent magnitude exceeds 100.')
        if b.denominator!=1: raise SymbolicRequired
        exponent=b.numerator
        if not a and exponent<0: raise MathError('Undefined or non-finite result.')
        # Preflight before allocating a potentially huge intermediate. The lower
        # bit bound is conservative; a final guard checks the exact result.
        if max(a.numerator.bit_length()-1,a.denominator.bit_length()-1)*abs(exponent)>MAX_BITS:
            raise MathError('Intermediate number too large.')
        return guard(a**exponent)
    name,args=node[1:]
    if name not in {'abs','floor','ceil','sqrt','factorial','factorial2','termial','binomial','mod'}:
        raise SymbolicRequired
    vals=[visit(arg) for arg in args]
    a=vals[0]
    if name=='mod': return modulo(a,vals[1])
    if name=='abs': return abs(a)
    if name=='floor': return Fraction(a.numerator//a.denominator)
    if name=='ceil': return Fraction(-(-a.numerator//a.denominator))
    if name=='factorial':
        n=integer(a,200)
        if n<0: raise MathError('Factorial requires a nonnegative integer.')
        return guard(Fraction(factorial(n)))
    if name in ('factorial2','termial'):
        n=integer(a,200 if name=='factorial2' else MAX_COUNT)
        if n<0: raise MathError(f'{name} requires a nonnegative integer.')
        return guard(Fraction(prod(range(n,0,-2)) if name=='factorial2' else n*(n+1)//2))
    if name=='binomial':
        n,k=integer(a,500),integer(vals[1],500)
        if not 0<=k<=n: raise MathError('Require 0 <= k <= n.')
        return guard(Fraction(comb(n,k)))
    if a<0: raise SymbolicRequired
    n,d=isqrt(a.numerator),isqrt(a.denominator)
    if n*n==a.numerator and d*d==a.denominator: return Fraction(n,d)
    raise SymbolicRequired


def evaluate_tree(left,right):
    validate_tree(left)
    if right is not None: validate_tree(right)
    value=visit(left)
    if right is not None and value!=visit(right):
        raise MathError('Equation is false or could not be verified exactly.')
    rendered=str(value)
    if len(rendered)>500: raise MathError('Result too large to display.')
    number=value.numerator if value.denominator==1 and abs(value)<=MAX_COUNT else None
    approximation=None
    if number is None:
        with localcontext() as ctx:
            ctx.prec=12
            approximation=str(Decimal(value.numerator)/Decimal(value.denominator))[:150]
    return {'ok':True,'result':rendered,'integer':number,'approximation':approximation}
