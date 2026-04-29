import os, sys
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
os.environ['KERAS_BACKEND'] = 'tensorflow'

import tensorflow as tf
import logging
logging.disable(logging.WARNING)

try:
    m = tf.keras.models.load_model('models/dhwani_v7_patched.keras', compile=False)
    print('INPUT:', m.input_shape)
    print('OUTPUT:', m.output_shape)
    sys.exit(0)
except Exception as e:
    print('ERROR:', type(e).__name__, str(e)[:200])
    sys.exit(1)
