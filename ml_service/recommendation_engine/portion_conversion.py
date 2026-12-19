import math


class PortionConversionError(ValueError):
    pass


def convert_quantity_to_grams(quantity, quantity_unit, food):
    if isinstance(quantity, bool):
        raise PortionConversionError("quantity must be numeric")
    try:
        quantity = float(quantity)
    except (TypeError, ValueError) as error:
        raise PortionConversionError("quantity must be numeric") from error
    if not math.isfinite(quantity) or quantity <= 0:
        raise PortionConversionError("quantity must be finite and greater than zero")

    unit = str(quantity_unit).strip().lower()
    serving_size_g = food.get("serving_size_g")
    serving_unit = str(food.get("serving_unit", "")).strip().lower()

    if unit == "g":
        return quantity
    if unit == "kg":
        return quantity * 1000.0
    if unit in {"serving", "portion"}:
        if serving_size_g is None:
            raise PortionConversionError(
                "serving_size_g is required for serving conversion"
            )
        return quantity * float(serving_size_g)
    if unit == serving_unit and serving_unit:
        if serving_size_g is None:
            raise PortionConversionError(
                "serving_size_g is required for unit conversion"
            )
        return quantity * float(serving_size_g)

    raise PortionConversionError(
        f"Unsupported quantity unit: {quantity_unit}"
    )
