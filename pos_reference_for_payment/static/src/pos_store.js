import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { makeAwaitable } from "@point_of_sale/app/utils/make_awaitable_dialog";
import { TextInputPopup } from "@point_of_sale/app/components/popups/text_input_popup/text_input_popup";

patch(PosStore.prototype, {
    async addLineToOrder(vals, order, opts = {}, configure = true) {
        // product_tmpl_id can be a record or a numeric id
        let template = vals.product_tmpl_id || vals.product_id?.product_tmpl_id;
        if (typeof template === "number") {
            template = this.data.models["product.template"].get(template);
        }
        // Ask only for flagged products that do not have a code yet
        if (template?.is_code && !vals.custom_code) {
            const code = await makeAwaitable(this.dialog, TextInputPopup, {
                title: _t("Custom Code"),
                placeholder: _t("Enter custom code"),
            });
            // Cancelled or empty: do not add the product
            if (!code?.trim()) {
                return;
            }
            // The same product cannot use one code twice in an order
            const currentOrder = order || this.getOrder();
            const isUsed = currentOrder.lines.some(
                (line) =>
                    line.product_id.product_tmpl_id.id === template.id &&
                    line.custom_code === code.trim()
            );
            if (isUsed) {
                this.dialog.add(AlertDialog, {
                    title: _t("Duplicate code"),
                    body: _t("This custom code is already used for this product."),
                });
                return;
            }
            // Pass the code into the new order line
            vals = { ...vals, custom_code: code.trim() };
        }
        // Continue with the standard Odoo logic
        return await super.addLineToOrder(vals, order, opts, configure);
    },
});
