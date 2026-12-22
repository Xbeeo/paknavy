import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { PosOrderline } from "@point_of_sale/app/models/pos_order_line";

patch(PosOrderline.prototype, {
    canBeMergedWith(orderline) {
        // Every unit of a coded product needs its own line
        if (this.product_id?.product_tmpl_id?.is_code) {
            return false;
        }
        return super.canBeMergedWith(orderline);
    },

    setQuantity(quantity, keep_price) {
        // Coded products allow only 1, -1 (refund), 0 or removing the line
        if (
            this.product_id?.product_tmpl_id?.is_code &&
            quantity !== "remove" &&
            ![0, 1].includes(Math.abs(Number(quantity || 0)))
        ) {
            return {
                title: _t("Quantity locked"),
                body: _t("Add the product again to enter a new custom code."),
            };
        }
        return super.setQuantity(quantity, keep_price);
    },
});
